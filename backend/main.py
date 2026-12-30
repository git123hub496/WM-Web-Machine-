from __future__ import annotations
import json, os, platform, shutil, subprocess, uuid
from pathlib import Path
from typing import Optional
import psutil
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, JSONResponse
from pydantic import BaseModel, Field

ROOT = Path(__file__).resolve().parent.parent
DATA = Path.home() / ".wm-web-machine"
IMAGES = DATA / "images"
DISKS = DATA / "disks"
VMS = DATA / "vms"
for p in (IMAGES, DISKS, VMS): p.mkdir(parents=True, exist_ok=True)
CATALOG = json.loads((ROOT / "backend" / "catalog.json").read_text())
app = FastAPI(title="WM Web Machine", version="0.1.0")
app.add_middleware(CORSMiddleware, allow_origins=["http://127.0.0.1:8765","http://localhost:8765"], allow_methods=["*"], allow_headers=["*"])

def host_info():
    system = platform.system().lower()
    machine = platform.machine().lower()
    arch = "aarch64" if machine in ("arm64","aarch64") else "x86_64" if machine in ("x86_64","amd64") else machine
    flags = set()
    try:
        if system == "linux":
            cpuinfo = Path("/proc/cpuinfo").read_text(errors="ignore").lower()
            if " vmx" in cpuinfo: flags.add("Intel VT-x")
            if " svm" in cpuinfo: flags.add("AMD-V")
        elif system == "windows":
            out = subprocess.run(["powershell","-NoProfile","-Command","(Get-CimInstance Win32_Processor | Select-Object -First 1 -ExpandProperty VirtualizationFirmwareEnabled)"],capture_output=True,text=True,timeout=5).stdout.strip().lower()
            if out == "true": flags.add("Firmware virtualization enabled (VT-x/AMD-V)")
        elif system == "darwin" and arch == "aarch64": flags.add("Apple Silicon virtualization")
    except Exception: pass
    qemu = shutil.which("qemu-system-aarch64" if arch == "aarch64" else "qemu-system-x86_64")
    accelerator = {"linux":"kvm","windows":"whpx","darwin":"hvf"}.get(system,"tcg")
    available = bool(qemu)
    if system == "linux": available = available and Path("/dev/kvm").exists()
    return {"os":system,"os_version":platform.version(),"architecture":arch,"cpu":platform.processor() or platform.machine(),"logical_cpus":os.cpu_count(),"ram_total_bytes":psutil.virtual_memory().total,"ram_available_bytes":psutil.virtual_memory().available,"gpu":"GPU enumeration is platform/driver-specific; not reliably exposed by the standard library","virtualization_extensions":sorted(flags),"qemu_path":qemu,"accelerator":accelerator if available else "tcg","hardware_acceleration_available":available,"nested_virtualization":"Must be enabled in host firmware/hypervisor; cannot be safely enabled automatically by this app."}

class CreateVM(BaseModel):
    name: str = Field(min_length=1,max_length=48)
    os_id: str
    image_path: Optional[str] = None
    memory_mb: Optional[int] = Field(default=None,ge=1024,le=131072)
    cpus: Optional[int] = Field(default=None,ge=1,le=64)
    disk_gb: Optional[int] = Field(default=None,ge=8,le=2048)

def safe_name(s): return "".join(c for c in s.lower() if c.isalnum() or c in "-_")[:48] or "vm"

def qemu_command(vm, info):
    profile = vm["profile"]; image = Path(vm["image_path"]) if vm.get("image_path") else None
    if image and (not image.exists() or not image.is_file()): raise HTTPException(400,"Guest image not found")
    qemu = info.get("qemu_path")
    if not qemu: raise HTTPException(409,"QEMU is not installed. Run the host setup script.")
    arch = info["architecture"]
    if arch not in profile["arch"]: raise HTTPException(409,f'{profile["name"]} does not have a configured {arch} guest profile.')
    machine = "q35" if arch == "x86_64" else "virt"
    accel = info["accelerator"]
    cmd = [qemu,"-name",vm["name"],"-machine",f"{machine},accel={accel}","-cpu","host" if accel in ("kvm","hvf","whpx") else "max","-smp",str(vm["cpus"]),"-m",str(vm["memory_mb"]),"-display","none","-serial","mon:stdio","-netdev","user,id=n1","-device","virtio-net-pci,netdev=n1"]
    disk = Path(vm["disk_path"])
    if not disk.exists():
        maker = shutil.which("qemu-img")
        if not maker: raise HTTPException(409,"qemu-img is required to create virtual disks.")
        subprocess.run([maker,"create","-f","qcow2",str(disk),f'{vm["disk_gb"]}G'],check=True,capture_output=True)
    cmd += ["-drive",f"file={disk},if=virtio,format=qcow2"]
    if image: cmd += ["-cdrom",str(image),"-boot","order=d"]
    if profile.get("firmware","") in ("uefi","uefi-secure"):
        candidates = [Path("/usr/share/OVMF/OVMF_CODE.fd"),Path("/usr/share/edk2/ovmf/OVMF_CODE.fd"),Path("/opt/homebrew/share/qemu/edk2-aarch64-code.fd")]
        firmware = next((p for p in candidates if p.exists()),None)
        if firmware: cmd += ["-drive",f"if=pflash,format=raw,readonly=on,file={firmware}"]
    if profile["family"] == "windows":
        cmd += ["-device","qemu-xhci","-device","usb-tablet"]
        swtpm = shutil.which("swtpm")
        if swtpm: cmd += ["-chardev",f"socket,id=chrtpm,path={vm['tpm_socket']}", "-tpmdev","emulator,id=tpm0,chardev=chrtpm","-device","tpm-tis,tpmdev=tpm0"]
    else: cmd += ["-device","virtio-vga","-device","usb-tablet"]
    # QEMU's VNC endpoint is loopback-only. A future gateway can proxy it to the PWA.
    port = 5900 + (int(vm["id"][:4],16) % 900)
    cmd += ["-vnc",f"127.0.0.1:{port-5900}"]
    return cmd

@app.get("/",response_class=HTMLResponse)
def home():
    return (ROOT/"frontend"/"index.html").read_text()

@app.get("/api/host")
def get_host(): return host_info()

@app.get("/api/catalog")
def get_catalog(): return CATALOG

@app.post("/api/vms")
def create_vm(req: CreateVM):
    profile = next((x for x in CATALOG["items"] if x["id"]==req.os_id),None)
    if not profile and req.os_id != "custom": raise HTTPException(404,"Unknown OS profile")
    if req.os_id == "custom": profile={"id":"custom","name":"Custom image","family":"linux","arch":["x86_64","aarch64"],"firmware":"uefi","ram_mb":4096,"cpus":2,"disk_gb":40}
    info=host_info()
    ident=uuid.uuid4().hex[:8]; name=safe_name(req.name)
    image_path=None
    if req.image_path:
        image=Path(req.image_path).expanduser().resolve()
        if not image.is_file(): raise HTTPException(400,"Image path does not exist")
        image_path=str(image)
    vm={"id":ident,"name":name,"os_id":req.os_id,"profile":profile,"image_path":image_path,"memory_mb":req.memory_mb or profile["ram_mb"],"cpus":req.cpus or profile["cpus"],"disk_gb":req.disk_gb or profile["disk_gb"],"disk_path":str(DISKS/f"{ident}.qcow2"),"tpm_socket":str(VMS/f"{ident}.tpm.sock"),"status":"stopped"}
    (VMS/f"{ident}.json").write_text(json.dumps(vm,indent=2))
    return {"vm":vm,"pwa_url":f"/vm/{ident}/"}

def load_vm(ident):
    p=VMS/f"{ident}.json"
    if not p.exists(): raise HTTPException(404,"VM not found")
    return json.loads(p.read_text()),p

@app.get("/api/vms")
def list_vms():
    return [json.loads(p.read_text()) for p in VMS.glob("*.json")]

@app.post("/api/vms/{ident}/start")
def start_vm(ident:str):
    vm,p=load_vm(ident); info=host_info()
    if vm.get("process_id") and psutil.pid_exists(vm["process_id"]): raise HTTPException(409,"VM already running")
    cmd=qemu_command(vm,info)
    log=open(VMS/f"{ident}.log","ab")
    proc=subprocess.Popen(cmd,stdin=subprocess.DEVNULL,stdout=log,stderr=subprocess.STDOUT,cwd=str(DATA),start_new_session=True)
    vm.update(status="running",process_id=proc.pid,command=cmd); p.write_text(json.dumps(vm,indent=2))
    return {"status":"running","pid":proc.pid,"console":"VNC is loopback-only; browser streaming gateway is not included yet."}

@app.post("/api/vms/{ident}/stop")
def stop_vm(ident:str):
    vm,p=load_vm(ident); pid=vm.get("process_id")
    if pid and psutil.pid_exists(pid):
        try: psutil.Process(pid).terminate()
        except psutil.Error: pass
    vm.update(status="stopped",process_id=None); p.write_text(json.dumps(vm,indent=2))
    return {"status":"stopped"}

@app.get("/vm/{ident}/",response_class=HTMLResponse)
def vm_window(ident:str):
    vm,_=load_vm(ident)
    return f"""<!doctype html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{vm['name']} — WM Web Machine</title><link rel="manifest" href="/vm/{ident}/manifest.json"><style>body{{margin:0;background:#10131b;color:#f4f6fb;font:16px system-ui;display:grid;place-items:center;height:100vh}}main{{text-align:center}}button{{padding:12px 20px;margin:6px;border:0;border-radius:10px;cursor:pointer}}</style></head><body><main><h1>{vm['name']}</h1><p>VM display gateway will connect here when configured.</p><button id="full">Enter fullscreen</button><button id="grab">Capture keyboard</button><p id="state">Press Ctrl+Alt+Shift+Escape to release.</p></main><script src="/static/vm.js"></script></body></html>"""

@app.get("/vm/{ident}/manifest.json")
def manifest(ident:str):
    vm,_=load_vm(ident)
    return JSONResponse({"id":f"/vm/{ident}/","name":vm["name"],"short_name":vm["name"][:12],"start_url":f"/vm/{ident}/","scope":f"/vm/{ident}/","display":"fullscreen","background_color":"#10131b","theme_color":"#10131b","icons":[{"src":"/static/icon.svg","sizes":"any","type":"image/svg+xml","purpose":"any maskable"}]})

@app.get("/static/vm.js")
def vm_js(): return (ROOT/"frontend"/"vm.js").read_text()

@app.get("/static/icon.svg")
def icon(): return (ROOT/"frontend"/"icon.svg").read_text()

@app.post("/api/catalog/{os_id}/download")
def download_info(os_id:str):
    profile=next((x for x in CATALOG["items"] if x["id"]==os_id),None)
    if not profile: raise HTTPException(404,"Unknown OS")
    if not profile.get("download_url"): return {"manual":True,"url":profile["url"],"message":"Open the official vendor page, download the image, then import it using its local path."}
    return {"manual":False,"url":profile["download_url"],"filename":profile["filename"],"message":"Use the download URL with a verified checksum before booting."}

@app.get("/api/vms/{ident}/command")
def show_command(ident:str):
    vm,_=load_vm(ident); return {"command":qemu_command(vm,host_info()),"warning":"Review command and firmware/TPM prerequisites before launch."}

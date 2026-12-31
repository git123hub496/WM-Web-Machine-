from __future__ import annotations
import json, os, platform, shutil, subprocess, uuid, urllib.request, threading, time
from pathlib import Path
from typing import Optional
import psutil
from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

ROOT = Path(__file__).resolve().parent.parent
DATA = Path.home() / ".wm-web-machine"
IMAGES, DISKS, VMS = DATA/"images", DATA/"disks", DATA/"vms"
for folder in (IMAGES, DISKS, VMS): folder.mkdir(parents=True, exist_ok=True)
CATALOG = json.loads((ROOT/"backend"/"catalog.json").read_text())
DOWNLOADS = {}
CATALOG_URL = "https://raw.githubusercontent.com/git123hub496/WM-Web-Machine-/main/backend/catalog.json"
CATALOG_LAST_FETCH = 0
LOCK = threading.Lock()
app = FastAPI(title="WM Web Machine", version="0.2.0")
app.mount("/static", StaticFiles(directory=ROOT/"frontend"), name="static")
# noVNC's browser-ready ES modules come from the full upstream distribution.
# Debian/ChromeOS Linux installs these under /usr/share/novnc; a bundled copy
# can also live in vendor/novnc. The npm package is CommonJS/lib-only and is
# deliberately not treated as a browser-ready core/ distribution.
NOVNC_CANDIDATES = [ROOT / "vendor" / "novnc", Path("/usr/share/novnc")]
NOVNC = next((path for path in NOVNC_CANDIDATES if (path / "core" / "rfb.js").is_file()), None)
if NOVNC is not None:
    app.mount("/novnc", StaticFiles(directory=NOVNC, check_dir=True), name="novnc")
else:
    @app.get("/novnc/core/rfb.js")
    def novnc_missing():
        return JSONResponse(
            status_code=503,
            content={"error": "noVNC browser files are missing", "fix": "Install the system noVNC package: sudo apt-get update && sudo apt-get install -y novnc, then restart AVM."},
        )
app.add_middleware(CORSMiddleware, allow_origins=["http://127.0.0.1:8765","http://localhost:8765"], allow_methods=["*"], allow_headers=["*"])

def host_info():
    system, machine = platform.system().lower(), platform.machine().lower()
    arch = "aarch64" if machine in ("arm64","aarch64") else "x86_64" if machine in ("x86_64","amd64") else machine
    flags = set()
    try:
        if system == "linux":
            cpuinfo=Path("/proc/cpuinfo").read_text(errors="ignore").lower()
            if " vmx" in cpuinfo: flags.add("Intel VT-x")
            if " svm" in cpuinfo: flags.add("AMD-V")
        elif system == "windows":
            ps="(Get-CimInstance Win32_Processor | Select-Object -First 1 -ExpandProperty VirtualizationFirmwareEnabled)"
            out=subprocess.run(["powershell","-NoProfile","-Command",ps],capture_output=True,text=True,timeout=6).stdout.strip().lower()
            if out=="true": flags.add("Firmware virtualization enabled")
        elif system=="darwin" and arch=="aarch64": flags.add("Apple Silicon")
    except Exception: pass
    qemu=shutil.which("qemu-system-aarch64" if arch=="aarch64" else "qemu-system-x86_64")
    requested={"linux":"kvm","windows":"whpx","darwin":"hvf"}.get(system,"tcg")
    accel_list=""
    if qemu:
        try:
            probe=subprocess.run([qemu,"-accel","help"],capture_output=True,text=True,timeout=5)
            accel_list=(probe.stdout+probe.stderr).lower()
        except Exception:
            pass
    acceleration=bool(qemu) and requested in accel_list
    if system=="linux":
        acceleration=acceleration and Path("/dev/kvm").exists()
    if system=="windows":
        try:
            hv=subprocess.run(["powershell","-NoProfile","-Command","(Get-CimInstance Win32_ComputerSystem).HypervisorPresent"],capture_output=True,text=True,timeout=5).stdout.lower()
            acceleration=acceleration and "true" in hv
        except Exception:
            acceleration=False
    if system=="darwin":
        acceleration=acceleration and bool(platform.mac_ver()[0])
    return {"os":system,"os_version":platform.version(),"architecture":arch,"cpu":platform.processor() or machine,"logical_cpus":os.cpu_count(),"ram_total_bytes":psutil.virtual_memory().total,"ram_available_bytes":psutil.virtual_memory().available,"virtualization_extensions":sorted(flags),"qemu_path":qemu,"accelerator":requested if acceleration else "tcg","hardware_acceleration_available":acceleration,"gpu":"GPU detection is not reliable through portable Python APIs; install a platform-specific probe for exact model/VRAM.","nested_virtualization":"Host firmware and hypervisor dependent; this application will not change BIOS/UEFI settings."}

class CreateVM(BaseModel):
    name: str = Field(min_length=1,max_length=48)
    os_id: str
    image_path: Optional[str] = None
    memory_mb: Optional[int] = Field(default=None,ge=1024,le=131072)
    cpus: Optional[int] = Field(default=None,ge=1,le=64)
    disk_gb: Optional[int] = Field(default=None,ge=8,le=2048)

def safe_name(s): return "".join(c for c in s.lower() if c.isalnum() or c in "-_")[:48] or "vm"

def iso_volume_label(image: Path) -> str:
    try:
        with image.open("rb") as stream:
            stream.seek(16 * 2048)
            descriptor = stream.read(2048)
        if len(descriptor) == 2048 and descriptor[1:6] == b"CD001" and descriptor[6] == 1:
            return descriptor[40:72].decode("ascii", errors="ignore").strip()
    except OSError:
        pass
    return ""

def iso_boot_arch(image: Path) -> Optional[str]:
    """Return the CPU an ISO boots on, judged by the loaders in /EFI/BOOT."""
    try:
        with image.open("rb") as f:
            def entries(record):
                f.seek(int.from_bytes(record[2:6], "little") * 2048)
                data = f.read(min(int.from_bytes(record[10:14], "little"), 1 << 20))
                i, found = 0, {}
                while i < len(data):
                    n = data[i]
                    if n == 0:
                        i = (i // 2048 + 1) * 2048
                        continue
                    r = data[i:i + n]
                    found[r[33:33 + r[32]].decode("ascii", "ignore").upper().split(";")[0].rstrip(".")] = r
                    i += n
                return found
            f.seek(16 * 2048)
            pvd = f.read(2048)
            if pvd[1:6] != b"CD001":
                return None
            names = entries(entries(entries(pvd[156:190])["EFI"])["BOOT"])
    except (OSError, KeyError, IndexError, ValueError):
        return None
    arm = any(n.startswith("BOOTAA64") for n in names)
    x86 = any(n.startswith("BOOTX64") for n in names)
    return "aarch64" if arm and not x86 else "x86_64" if x86 and not arm else None


def os_icon(vm) -> str:
    image = vm.get("image_path")
    label = iso_volume_label(Path(image)) if image else ""
    raw = " ".join([vm.get("name", ""), vm.get("os_id", ""), vm.get("profile", {}).get("id", ""), label])
    text = "".join(c for c in raw.lower() if c.isalnum())
    for key in ("linuxmint", "ubuntu", "debian", "fedora", "kali", "archlinux", "manjaro", "opensuse",
                "rocky", "alpine", "freebsd", "chromeos", "macos", "windows"):
        if key in text or (key == "linuxmint" and "mint" in text):
            return key
    return "linux"


def profile_for_image(os_id: str, profile: dict, image: Optional[Path]) -> dict:
    if os_id != "custom" or image is None:
        return profile
    label = iso_volume_label(image).upper().replace(" ", "")
    if label.startswith("CCCOMA_A64FRE") or "ARM64" in label:
        return {**profile, "id": "windows11-arm64", "name": "Windows 11 ARM64", "family": "windows", "arch": ["aarch64"], "firmware": "uefi-secure", "ram_mb": 8192, "cpus": 4, "disk_gb": 80}
    if label.startswith("CCCOMA_X64FRE"):
        return {**profile, "id": "windows11", "name": "Windows 11 x86-64", "family": "windows", "arch": ["x86_64"], "firmware": "uefi-secure", "ram_mb": 8192, "cpus": 4, "disk_gb": 80}
    return profile

def load_vm(ident):
    if not ident.isalnum() or len(ident)>16: raise HTTPException(400,"Invalid VM ID")
    p=VMS/f"{ident}.json"
    if not p.exists(): raise HTTPException(404,"VM not found")
    vm=json.loads(p.read_text())
    # Upgrade older Custom VMs in place when their ISO identifies Windows media.
    image=Path(vm["image_path"]) if vm.get("image_path") else None
    detected=profile_for_image(vm.get("os_id","custom"), vm.get("profile",{}), image)
    if detected != vm.get("profile"):
        vm["profile"]=detected
        p.write_text(json.dumps(vm,indent=2))
    return vm,p

def qemu_command(vm, info):
    profile = vm["profile"]
    image = Path(vm["image_path"]) if vm.get("image_path") else None
    if not image:
        raise HTTPException(409, "Choose an installation ISO/image before starting this VM.")
    if not image.is_file():
        raise HTTPException(400, "Guest image not found.")
    qemu = info["qemu_path"]
    if not qemu:
        raise HTTPException(409, "QEMU is not installed. Run the host setup script.")
    host_arch = info["architecture"]
    arch = iso_boot_arch(image) or host_arch
    if arch != host_arch:
        qemu = shutil.which(f"qemu-system-{arch}")
        if not qemu:
            package = "qemu-system-x86" if arch == "x86_64" else "qemu-system-arm"
            raise HTTPException(409, f"This is an {arch} ISO on an {host_arch} computer. Install {package}, or use an {host_arch} ISO.")
    if arch not in profile["arch"]:
        raise HTTPException(409, f'{profile["name"]} has no {arch} guest profile.')
    if profile["family"] == "chromeos":
        raise HTTPException(409, "ChromeOS recovery media is device-specific and is not a supported generic QEMU guest.")
    if profile["family"] == "macos":
        raise HTTPException(409, "Apple Silicon macOS uses Apple restore images and virtualization APIs; this QEMU guest path does not support it.")
    accel = info["accelerator"] if arch == host_arch else "tcg"
    cpu = "host" if accel in ("kvm", "hvf") else "max"
    machine = "q35" if arch == "x86_64" else "virt"
    display = int(vm["id"][:4], 16) % 800
    wsport = 5700 + display
    cmd = [qemu, "-name", vm["name"], "-machine", f"{machine},accel={accel}",
           "-cpu", cpu, "-smp", str(vm["cpus"]), "-m", str(vm["memory_mb"]),
           "-display", "none", "-monitor", "none", "-serial", "none", "-parallel", "none",
           "-netdev", "user,id=net0", "-device", "virtio-net-pci,netdev=net0",
           "-boot", "menu=on", "-vnc", f"127.0.0.1:{display},websocket={wsport}"]
    is_windows = profile["family"] == "windows"
    if arch == "aarch64":
        # Use the broadly supported USB mass-storage path for every ARM ISO.
        # A generic SCSI optical device is not consistently enumerated by
        # AAVMF across distributions and can leave the guest in the UEFI shell.
        cmd += ["-device", "qemu-xhci,id=usb",
                "-drive", f"if=none,id=installmedia,media=cdrom,readonly=on,file={image}",
                "-device", "usb-storage,drive=installmedia,bus=usb.0,bootindex=1"]
    else:
        cmd += ["-drive", f"if=none,id=installmedia,media=cdrom,readonly=on,file={image}",
                "-device", "ide-cd,drive=installmedia,bootindex=1"]
    if arch == "aarch64":
        cmd += ["-device", "ramfb" if is_windows else "virtio-gpu-pci",
                "-device", "usb-kbd,bus=usb.0", "-device", "usb-tablet,bus=usb.0"]
    else:
        cmd += ["-device", "qemu-xhci,id=usb", "-device", "usb-tablet,bus=usb.0"]
    if arch == "aarch64":
        firmware_dir = Path("/usr/share/AAVMF")
        if is_windows:
            firmware_pairs = [
                (firmware_dir / "AAVMF_CODE.ms.fd", firmware_dir / "AAVMF_VARS.ms.fd"),
                (firmware_dir / "AAVMF_CODE.secboot.fd", firmware_dir / "AAVMF_VARS.ms.fd"),
                (firmware_dir / "AAVMF_CODE.no-secboot.fd", firmware_dir / "AAVMF_VARS.fd"),
                (Path("/usr/share/qemu-efi-aarch64/QEMU_EFI.fd"), None),
            ]
        else:
            firmware_pairs = [
                (firmware_dir / "AAVMF_CODE.no-secboot.fd", firmware_dir / "AAVMF_VARS.fd"),
                (firmware_dir / "AAVMF_CODE.fd", firmware_dir / "AAVMF_VARS.fd"),
                (Path("/usr/share/qemu-efi-aarch64/QEMU_EFI.fd"), None),
            ]
        firmware = next(((code, vars_template) for code, vars_template in firmware_pairs
                         if code.is_file() and (vars_template is None or vars_template.is_file())), None)
        if firmware is None:
            raise HTTPException(409, "ARM UEFI firmware is missing. Install it with: sudo apt-get update && sudo apt-get install -y qemu-efi-aarch64")
        code, vars_template = firmware
        cmd += ["-drive", f"if=pflash,format=raw,readonly=on,file={code}"]
        if vars_template is not None:
            vars_path = DISKS / f"{vm['id']}_AAVMF_VARS.fd"
            if not vars_path.exists():
                shutil.copy2(vars_template, vars_path)
            cmd += ["-drive", f"if=pflash,format=raw,file={vars_path}"]
        else:
            cmd += ["-bios", str(code)]
    if arch == "aarch64" and is_windows:
        cmd += ["-drive", f"if=none,id=osdisk,file={vm['disk_path']},format=qcow2",
                "-device", f"nvme,drive=osdisk,serial=AVM{vm['id']},bootindex=2"]
    elif is_windows:
        cmd += ["-device", "ich9-ahci,id=sata",
                "-drive", f"file={vm['disk_path']},if=none,id=osdisk,format=qcow2",
                "-device", "ide-hd,drive=osdisk,bus=sata.0"]
    else:
        cmd += ["-drive", f"file={vm['disk_path']},if=virtio,format=qcow2"]
    return cmd, wsport

@app.get("/",response_class=HTMLResponse)
def home(): return (ROOT/"frontend"/"index.html").read_text()
@app.get("/api/host")
def get_host(): return host_info()
@app.get("/api/catalog")
def get_catalog():
    global CATALOG, CATALOG_LAST_FETCH
    # GitHub is the live catalog source; bundled JSON remains an offline fallback.
    if time.time() - CATALOG_LAST_FETCH > 300:
        try:
            req = urllib.request.Request(CATALOG_URL, headers={"User-Agent": "AVM-OS-Catalog/1.0"})
            with urllib.request.urlopen(req, timeout=4) as response:
                remote = json.loads(response.read().decode("utf-8"))
            if isinstance(remote.get("items"), list):
                CATALOG = remote
                CATALOG_LAST_FETCH = time.time()
        except Exception:
            CATALOG_LAST_FETCH = time.time()
    arch = host_info()["architecture"]
    matching = [item for item in CATALOG["items"] if arch in item.get("arch", [])]
    matching.sort(key=lambda item: (not item.get("recommended", False), item.get("name", "")))
    return {"items": matching, "host_architecture": arch, "catalog_source": "GitHub (with bundled offline fallback)"}

@app.post("/api/images/upload")
async def upload_image(filename: str, request: Request):
    # Browser file picker uploads directly to AVM; only the server stores the file.
    clean = Path(filename).name
    suffix = Path(clean).suffix.lower()
    if suffix not in {".iso", ".img", ".qcow2", ".raw", ".vhd", ".vhdx"}:
        raise HTTPException(400, "Choose an ISO, IMG, QCOW2, RAW, VHD, or VHDX file.")
    ident = uuid.uuid4().hex
    dest = IMAGES / f"{ident}{suffix}"
    total = 0
    try:
        with open(dest, "wb") as output:
            async for chunk in request.stream():
                total += len(chunk)
                if total > 100 * 1024 * 1024 * 1024:
                    raise HTTPException(413, "Image file is larger than the 100 GB upload limit.")
                output.write(chunk)
        if total == 0:
            raise HTTPException(400, "The selected file is empty.")
    except Exception:
        dest.unlink(missing_ok=True)
        raise
    return {"path": str(dest), "filename": clean, "size": total, "url": f"/api/images/{dest.name}"}

@app.get("/api/images/{filename}")
def view_image(filename: str):
    # Serve only files stored in AVM's managed image directory.
    clean = Path(filename).name
    target = (IMAGES / clean).resolve()
    if target.parent != IMAGES.resolve() or not target.is_file():
        raise HTTPException(404, "Image not found.")
    return FileResponse(target, headers={'Content-Disposition': f'inline; filename="{clean}"'})

@app.post("/api/vms")
def create_vm(req:CreateVM):
    profile=next((x for x in CATALOG["items"] if x["id"]==req.os_id),None)
    if not profile and req.os_id!="custom": raise HTTPException(404,"This OS is not available for the host architecture.")
    if profile and profile.get("installable") is False: raise HTTPException(409,profile.get("notes","This image is not supported as a virtual machine."))
    if req.os_id=="custom": profile={"id":"custom","name":"Custom image","family":"linux","arch":["x86_64","aarch64"],"firmware":"uefi","ram_mb":4096,"cpus":2,"disk_gb":40}
    image_path=None
    image=None
    if req.image_path:
        image=Path(req.image_path).expanduser().resolve()
        if not image.is_file(): raise HTTPException(400,"Image path does not exist")
        image_path=str(image)
    profile=profile_for_image(req.os_id, profile, image)
    ident=uuid.uuid4().hex[:8]; name=safe_name(req.name)
    vm={"id":ident,"name":name,"os_id":req.os_id,"profile":profile,"image_path":image_path,"memory_mb":req.memory_mb or profile["ram_mb"],"cpus":req.cpus or profile["cpus"],"disk_gb":req.disk_gb or profile["disk_gb"],"disk_path":str(DISKS/f"{ident}.qcow2"),"status":"stopped","process_id":None,"wsport":None}
    (VMS/f"{ident}.json").write_text(json.dumps(vm,indent=2))
    return {"vm":vm}

@app.delete("/api/vms/{ident}")
def delete_vm(ident: str):
    vm, metadata_path = load_vm(ident)
    # Stop the guest before removing its files.
    pid = vm.get("process_id")
    if pid and psutil.pid_exists(pid):
        try:
            proc = psutil.Process(pid)
            proc.terminate()
            try:
                proc.wait(timeout=8)
            except psutil.TimeoutExpired:
                proc.kill()
                proc.wait(timeout=3)
        except psutil.NoSuchProcess:
            pass
        except psutil.Error as exc:
            raise HTTPException(500, f"Could not stop VM before deletion: {exc}")
    # Keep imported ISO/image files; they may be shared by other VMs.
    disk_path = Path(vm.get("disk_path", "")).resolve() if vm.get("disk_path") else None
    if disk_path and disk_path.parent == DISKS.resolve():
        disk_path.unlink(missing_ok=True)
    (VMS / f"{ident}.log").unlink(missing_ok=True)
    metadata_path.unlink(missing_ok=True)
    return {"status": "deleted", "id": ident}


@app.get("/api/vms")
def list_vms():
    result=[]
    for p in VMS.glob("*.json"):
        vm=json.loads(p.read_text()); pid=vm.get("process_id")
        vm["status"]="running" if pid and psutil.pid_exists(pid) else "stopped"
        vm["icon"]=os_icon(vm)
        result.append(vm)
    return result

@app.post("/api/vms/{ident}/start")
def start_vm(ident:str):
    vm,p=load_vm(ident)
    if vm.get("process_id") and psutil.pid_exists(vm["process_id"]): raise HTTPException(409,"VM already running")
    cmd,wsport=qemu_command(vm,host_info())
    maker=shutil.which("qemu-img")
    if not maker: raise HTTPException(409,"qemu-img is required; install the QEMU utilities package.")
    if not Path(vm["disk_path"]).exists():
        subprocess.run([maker,"create","-f","qcow2",vm["disk_path"],f'{vm["disk_gb"]}G'],check=True,capture_output=True)
    log=open(VMS/f"{ident}.log","wb")
    try: proc=subprocess.Popen(cmd,stdin=subprocess.DEVNULL,stdout=log,stderr=subprocess.STDOUT,cwd=str(DATA),start_new_session=(os.name!="nt"),creationflags=(subprocess.CREATE_NEW_PROCESS_GROUP if os.name=="nt" else 0))
    except Exception as e: log.close(); raise HTTPException(500,f"Could not launch QEMU: {e}")
    time.sleep(0.8)
    if proc.poll() is not None:
        log.close()
        detail=(VMS/f"{ident}.log").read_text(errors="replace")[-6000:]
        raise HTTPException(500,"QEMU exited immediately. " + (detail or f"QEMU exit code: {proc.returncode}"))
    log.close()
    vm.update(status="running",process_id=proc.pid,wsport=wsport,command=cmd); p.write_text(json.dumps(vm,indent=2))
    return {"status":"running","pid":proc.pid,"websocket_port":wsport}

@app.get("/api/vms/{ident}/logs")
def get_vm_logs(ident: str):
    vm, _ = load_vm(ident)
    log_path = VMS / f"{ident}.log"
    log_text = log_path.read_text(errors="replace") if log_path.exists() else ""
    pid = vm.get("process_id")
    running = bool(pid and psutil.pid_exists(pid))
    return {"id": ident, "name": vm.get("name"), "status": "running" if running else "stopped",
            "process_id": pid, "log": log_text[-16000:] or "No QEMU log output has been recorded yet."}


@app.post("/api/vms/{ident}/stop")
def stop_vm(ident:str):
    vm,p=load_vm(ident); pid=vm.get("process_id")
    if pid and psutil.pid_exists(pid):
        try:
            proc=psutil.Process(pid)
            proc.terminate()
            try: proc.wait(timeout=8)
            except psutil.TimeoutExpired: proc.kill()
        except psutil.Error: pass
    vm.update(status="stopped",process_id=None,wsport=None); p.write_text(json.dumps(vm,indent=2))
    return {"status":"stopped"}

@app.get("/api/vms/{ident}/command")
def show_command(ident:str):
    vm,_=load_vm(ident); cmd,port=qemu_command(vm,host_info())
    return {"command":cmd,"websocket_port":port,"warning":"Windows secure-boot/TPM provisioning and host-specific firmware paths still require configuration."}

@app.get("/vm/{ident}/",response_class=HTMLResponse)
def vm_window(ident:str):
    vm,_=load_vm(ident)
    return f"""<!doctype html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{vm['name']} — WM Web Machine</title><style>html,body{{margin:0;width:100%;height:100%;background:#050b1a;color:#eaf1ff;font:14px system-ui}}header{{height:48px;display:flex;align-items:center;justify-content:space-between;padding:0 14px;background:#0b1736;border-bottom:1px solid #1e3566}}#screen{{height:calc(100% - 48px);width:100%;display:flex;align-items:center;justify-content:center}}#screen canvas{{max-width:100%;max-height:100%}}button{{padding:7px 12px;margin-left:6px;border:1px solid #2c4a86;background:#132450;color:#eaf1ff;border-radius:8px;cursor:pointer}}#status{{color:#9db1da}}#screen canvas{{outline:0}}</style></head><body><header><b>{vm['name']}</b><span id="status">Starting display…</span><span><button id="full">Fullscreen</button><button id="grab">Keyboard capture</button><button id="release">Release (Ctrl+Alt+Shift+Esc)</button></span></header><div id="screen" tabindex="0"></div><script type="module" src="/static/vm.js"></script></body></html>"""

@app.post("/api/catalog/{os_id}/download")
def download_os(os_id:str):
    profile=next((x for x in CATALOG["items"] if x["id"]==os_id),None)
    if not profile: raise HTTPException(404,"Unknown OS")
    if host_info()["architecture"] not in profile.get("arch", []):
        raise HTTPException(409,"This download does not match the host CPU architecture.")
    if profile.get("installable") is False:
        return {"manual": True, "url": profile.get("url"), "message": profile.get("notes", "This is not a supported virtual-machine installer.")}
    url=profile.get("download_url")
    if not url: return {"manual":True,"url":profile["url"],"message":profile.get("notes") or "This vendor requires its official download workflow. Download the image and select its local path when creating the VM."}
    job=uuid.uuid4().hex[:10]; dest=IMAGES/profile["filename"]
    with LOCK: DOWNLOADS[job]={"id":job,"status":"queued","progress":0,"path":str(dest),"error":None}
    def worker():
        try:
            with LOCK: DOWNLOADS[job]["status"]="downloading"
            req=urllib.request.Request(url,headers={"User-Agent":"WM-Web-Machine/0.2"})
            with urllib.request.urlopen(req,timeout=30) as response, open(dest.with_suffix(dest.suffix+".part"),"wb") as out:
                total=int(response.headers.get("Content-Length") or 0); done=0
                while True:
                    chunk=response.read(1024*1024)
                    if not chunk: break
                    out.write(chunk); done+=len(chunk)
                    with LOCK: DOWNLOADS[job]["progress"]=round(done*100/total,1) if total else None
            dest.with_suffix(dest.suffix+".part").replace(dest)
            with LOCK: DOWNLOADS[job].update(status="complete",progress=100,path=str(dest))
        except Exception as e:
            with LOCK: DOWNLOADS[job].update(status="error",error=str(e))
    threading.Thread(target=worker,daemon=True).start()
    return {"job_id":job}

@app.get("/api/downloads/{job}")
def download_status(job:str):
    with LOCK:
        if job not in DOWNLOADS: raise HTTPException(404,"Download job not found")
        result = dict(DOWNLOADS[job])
        if result.get("status") == "complete": result["url"] = f"/api/images/{Path(result['path']).name}"
        return result

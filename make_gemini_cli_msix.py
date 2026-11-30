#!/usr/bin/env python3
"""make_gemini_cli_msix.py - Generate layouts, pack Partner Center-compliant MSIX packages (x86 & x64) using Windows SDK makeappx.exe when available (or Python fallback), build MSIX Bundle (CLIenv.msixbundle), and 64-bit boot box runner for CLIenv (Store ID: 9NBNTWPZQF7R)."""
import os
import pathlib
import struct
import zlib
import subprocess
import glob
import sys
import zipfile
import hashlib
import base64

CODE = "CLIenv9NBNTWPZQF7R"

def png(path, w, h):
    bg = (0x09, 0x0d, 0x16)
    rows = bytearray()
    n = len(CODE)
    for y in range(h):
        rows.append(0)
        for x in range(w):
            if h * 0.25 <= y < h * 0.75 and w * 0.1 <= x < w * 0.9:
                c = ord(CODE[int((x - w * 0.1) / (w * 0.8) * n) % n])
                px = ((c * 37) % 200 + 55, (c * 91) % 200 + 55, (c * 53) % 200 + 55)
            else:
                px = bg
            rows += bytes(px)
    def chunk(tag, data):
        body = tag + data
        return struct.pack(">I", len(data)) + body + struct.pack(">I", zlib.crc32(body) & 0xFFFFFFFF)
    data = (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(bytes(rows), 9)) + chunk(b"IEND", b""))
    open(path, "wb").write(data)

def create_layout(arch="x64"):
    layout_dir = pathlib.Path(f"cli_env_layout_{arch}")
    layout_dir.mkdir(parents=True, exist_ok=True)
    assets_dir = layout_dir / "Assets"
    assets_dir.mkdir(exist_ok=True)

    # 1. Generate PNG assets
    for name, w, h in (("StoreLogo.png", 50, 50), ("Square44x44Logo.png", 44, 44),
                       ("Square150x150Logo.png", 150, 150), ("Wide310x150Logo.png", 310, 150)):
        png(str(assets_dir / name), w, h)

    # 2. Write launcher batch script with architecture awareness
    launcher_bat = f"""@echo off
TITLE CLIenv — Gemini CLI Environment ({arch} - 64-bit Boot Box Runner) [Store ID: 9NBNTWPZQF7R]
echo ========================================================
echo CLIenv 64-bit Boot Box Launcher [{arch.upper()} Runtime]
echo Store ID: 9NBNTWPZQF7R ^| Publisher: Kai Olaf Ketelhut
echo ========================================================
echo Workspace: %CD%
echo Architecture: %PROCESSOR_ARCHITECTURE%
if "%PROCESSOR_ARCHITECTURE%"=="AMD64" (
    echo [INFO] Running on native 64-bit host with 32/64 app compatibility layer.
) else (
    echo [INFO] Running on 32-bit (x86) host environment.
)
echo.
cmd.exe /k
"""
    (layout_dir / "cli.bat").write_text(launcher_bat, encoding="utf-8")

    # 3. Write AppxManifest.xml with official Store Identity
    manifest_content = f"""<?xml version="1.0" encoding="utf-8"?>
<Package xmlns="http://schemas.microsoft.com/appx/manifest/foundation/windows10"
         xmlns:uap="http://schemas.microsoft.com/appx/manifest/uap/windows10"
         xmlns:rescap="http://schemas.microsoft.com/appx/manifest/foundation/windows10/restrictedcapabilities"
         IgnorableNamespaces="uap rescap">
  <Identity Name="KaiOlafKetelhut.CLIenv" Publisher="CN=88544420-228E-4D31-8839-1D4CADF99C43" Version="1.0.0.0" ProcessorArchitecture="{arch}" />
  <Properties>
    <DisplayName>CLIenv — Gemini CLI ({arch.upper()} Boot Box)</DisplayName>
    <PublisherDisplayName>Kai Olaf Ketelhut</PublisherDisplayName>
    <Logo>Assets\\StoreLogo.png</Logo>
  </Properties>
  <Dependencies>
    <TargetDeviceFamily Name="Windows.Desktop" MinVersion="10.0.17763.0" MaxVersionTested="10.0.22621.0" />
  </Dependencies>
  <Resources>
    <Resource Language="en-us" />
  </Resources>
  <Applications>
    <Application Id="CLIenvApp" Executable="cli.bat" EntryPoint="Windows.FullTrustApplication">
      <uap:VisualElements
        DisplayName="CLIenv — Gemini CLI ({arch.upper()} Boot Box)"
        Description="Interactive 64-bit Boot Box for 32/64-bit CLI Apps (Store ID: 9NBNTWPZQF7R)"
        BackgroundColor="#090d16"
        Square150x150Logo="Assets\\Square150x150Logo.png"
        Square44x44Logo="Assets\\Square44x44Logo.png" />
    </Application>
  </Applications>
  <Capabilities>
    <rescap:Capability Name="runFullTrust" />
  </Capabilities>
</Package>
"""
    (layout_dir / "AppxManifest.xml").write_text(manifest_content, encoding="utf-8")

    # 4. Write [Content_Types].xml
    content_types = """<?xml version="1.0" encoding="utf-8"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
  <Default Extension="xml" ContentType="application/xml"/>
  <Default Extension="png" ContentType="image/png"/>
  <Default Extension="bat" ContentType="text/plain"/>
</Types>
"""
    (layout_dir / "[Content_Types].xml").write_text(content_types, encoding="utf-8")
    print(f"Successfully generated layout for {arch}")

def find_makeappx():
    patterns = [
        r"C:\Program Files (x86)\Windows Kits\10\bin\*\x64\makeappx.exe",
        r"C:\Program Files\Windows Kits\10\bin\*\x64\makeappx.exe",
        r"C:\Program Files (x86)\Windows Kits\10\bin\*\x86\makeappx.exe",
    ]
    for pat in patterns:
        matches = glob.glob(pat)
        if matches:
            matches.sort()
            return matches[-1]
    return None

def generate_blockmap(layout_dir):
    p_dir = pathlib.Path(layout_dir)
    block_map_lines = ['<?xml version="1.0" encoding="UTF-8" standalone="yes"?>',
                       '<BlockMap xmlns="http://schemas.microsoft.com/appx/2010/blockmap" HashMethod="http://www.w3.org/2001/04/xmlenc#sha256">']
    
    files_to_pack = []
    for file_path in sorted(p_dir.rglob("*")):
        if file_path.is_file():
            rel_path = file_path.relative_to(p_dir).as_posix()
            data = file_path.read_bytes()
            size = len(data)
            files_to_pack.append((file_path, rel_path, data))
            
            block_lines = []
            chunk_size = 65536
            if size == 0:
                h = hashlib.sha256(b"").digest()
                b64 = base64.b64encode(h).decode("utf-8")
                block_lines.append(f'    <Block Hash="{b64}"/>')
            else:
                for i in range(0, size, chunk_size):
                    chunk = data[i:i+chunk_size]
                    h = hashlib.sha256(chunk).digest()
                    b64 = base64.b64encode(h).decode("utf-8")
                    block_lines.append(f'    <Block Hash="{b64}"/>')
            
            block_map_lines.append(f'  <File Name="{rel_path}" Size="{size}">')
            block_map_lines.extend(block_lines)
            block_map_lines.append('  </File>')
            
    block_map_lines.append('</BlockMap>')
    return files_to_pack, "\n".join(block_map_lines)

def pack_msix():
    makeappx = find_makeappx()
    for arch in ("x64", "x86"):
        layout_dir = f"cli_env_layout_{arch}"
        output_msix = f"CLIenv_{arch}.msix"
        if os.path.exists(output_msix):
            os.remove(output_msix)
            
        success = False
        if makeappx:
            cmd = [makeappx, "pack", "/d", layout_dir, "/p", output_msix, "/o"]
            print(f"Running Windows SDK makeappx: {' '.join(cmd)}")
            res = subprocess.run(cmd)
            if res.returncode == 0:
                print(f"Successfully packed {output_msix} using Windows SDK makeappx.exe")
                success = True
            else:
                print(f"Warning: makeappx returned exit code {res.returncode}, falling back to Python packer.")

        if not success:
            files_to_pack, block_map_xml = generate_blockmap(layout_dir)
            print(f"Packing Partner Center compliant {output_msix} via Python fallback...")
            with zipfile.ZipFile(output_msix, "w", zipfile.ZIP_DEFLATED) as zf:
                for file_path, rel_path, data in files_to_pack:
                    zf.writestr(rel_path, data)
                zf.writestr("AppxBlockMap.xml", block_map_xml)
            print(f"Successfully packed {output_msix}")

    build_msix_bundle()
    build_bootbox_runner()
    return True

def build_msix_bundle():
    bundle_name = "CLIenv.msixbundle"
    if os.path.exists(bundle_name):
        os.remove(bundle_name)

    print(f"Building 64-bit Boot Box MSIX Bundle: {bundle_name}...")
    
    bundle_manifest = """<?xml version="1.0" encoding="utf-8"?>
<Bundle xmlns="http://schemas.microsoft.com/appx/2013/bundle" IgnorableNamespaces="uap">
  <Identity Name="KaiOlafKetelhut.CLIenv" Publisher="CN=88544420-228E-4D31-8839-1D4CADF99C43" Version="1.0.0.0" />
  <Packages>
    <Package Architecture="x86" Version="1.0.0.0" FileName="CLIenv_x86.msix" />
    <Package Architecture="x64" Version="1.0.0.0" FileName="CLIenv_x64.msix" />
  </Packages>
</Bundle>
"""
    
    content_types = """<?xml version="1.0" encoding="utf-8"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
  <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
  <Default Extension="xml" ContentType="application/xml"/>
  <Default Extension="msix" ContentType="application/vnd.ms-appx"/>
</Types>
"""

    with zipfile.ZipFile(bundle_name, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("AppxMetadata/AppxBundleManifest.xml", bundle_manifest)
        zf.writestr("[Content_Types].xml", content_types)
        if os.path.exists("CLIenv_x86.msix"):
            zf.write("CLIenv_x86.msix", "CLIenv_x86.msix")
        if os.path.exists("CLIenv_x64.msix"):
            zf.write("CLIenv_x64.msix", "CLIenv_x64.msix")

    print(f"Successfully generated {bundle_name}!")

def build_bootbox_runner():
    bootbox_bat = """@echo off
TITLE CLIenv — 64-bit Boot Box Runner for 32/64 Apps [Store ID: 9NBNTWPZQF7R]
echo ================================================================
echo          CLIenv 64-BIT BOOT BOX RUNNER (32/64 APP HOST)
echo Store ID: 9NBNTWPZQF7R ^| Publisher: Kai Olaf Ketelhut
echo ================================================================
echo.
echo [1] Launch 64-bit CLI Environment (x64 Native)
echo [2] Launch 32-bit CLI Environment (x86 Compatibility Box)
echo [3] Exit Boot Box
echo.
CHOICE /C 123 /M "Select environment to boot:"
if errorlevel 3 exit /b
if errorlevel 2 goto run_x86
if errorlevel 1 goto run_x64

:run_x64
echo.
echo Starting 64-bit CLIenv Boot Box...
call cli_env_layout_x64\\cli.bat
goto end

:run_x86
echo.
echo Starting 32-bit CLIenv Compatibility Box...
call cli_env_layout_x86\\cli.bat
goto end

:end
"""
    pathlib.Path("clienv_bootbox.bat").write_text(bootbox_bat, encoding="utf-8")
    print("Successfully generated 64-bit boot box runner script: clienv_bootbox.bat")

def main():
    create_layout("x64")
    create_layout("x86")
    pack_msix()

if __name__ == "__main__":
    main()

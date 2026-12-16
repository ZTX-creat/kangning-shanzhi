import os
import subprocess
import sys
from pathlib import Path


def build():
    if sys.platform != "win32":
        return None
    output = Path(__file__).resolve().parent.parent / ".cache" / "ReadPhoto.exe"
    source = Path(__file__).with_name("ReadPhoto.cs")
    if output.is_file() and output.stat().st_mtime >= source.stat().st_mtime:
        return output
    windows = Path(os.environ["SystemRoot"])
    framework = windows / "Microsoft.NET/Framework64/v4.0.30319"
    metadata = windows / "System32/WinMetadata"
    refs = [metadata / f"Windows.{n}.winmd" for n in ("Media", "Storage", "Graphics", "Foundation", "Globalization")]
    refs.extend([framework / "System.Runtime.WindowsRuntime.dll", framework / "System.Runtime.dll",
                 framework / "System.Runtime.InteropServices.WindowsRuntime.dll"])
    output.parent.mkdir(exist_ok=True)
    subprocess.run([str(framework / "csc.exe"), "/nologo", "/out:" + str(output),
                    *["/reference:" + str(f) for f in refs], str(source)], check=True,
                   creationflags=subprocess.CREATE_NO_WINDOW, timeout=25)
    return output


if __name__ == "__main__":
    print(build())

"""Windows taskbar identity for the launcher, its shortcuts and app-mode Edge."""
from pathlib import Path
import re

APP_ID = 'BioPeach.LiteratureKing.Desktop'
NAME = '我是文献大王'


def set_process_id():
    from win32com.shell import shell
    shell.SetCurrentProcessExplicitAppUserModelID(APP_ID)


def _string(value):
    import pythoncom
    from win32com.propsys import propsys
    # pywin32 defaults to VT_BSTR. Windows Shell properties require VT_LPWSTR.
    return propsys.PROPVARIANTType(value, pythoncom.VT_LPWSTR)


def desktop():
    from win32com.shell import shell, shellcon
    return Path(shell.SHGetFolderPath(0, shellcon.CSIDL_DESKTOPDIRECTORY, None, 0))


def shortcut(path, exe, *, create=False):
    """Stamp an installer link, without retargeting other installations or custom links."""
    import pythoncom
    from win32com import storagecon
    from win32com.propsys import pscon, propsys
    from win32com.shell import shell

    link = pythoncom.CoCreateInstance(shell.CLSID_ShellLink, None,
                                     pythoncom.CLSCTX_INPROC_SERVER, shell.IID_IShellLink)
    file = link.QueryInterface(pythoncom.IID_IPersistFile)
    if path.is_symlink() or path.is_junction():
        return False
    if path.exists():
        file.Load(str(path), storagecon.STGM_READWRITE)
        if link.GetArguments() or Path(link.GetPath(shell.SLGP_RAWPATH)[0]) != exe:
            return False
    elif create:
        link.SetPath(str(exe))
        link.SetWorkingDirectory(str(exe.parent))
        link.SetIconLocation(str(exe), 0)
    else:
        return False
    store = link.QueryInterface(propsys.IID_IPropertyStore)
    if store.GetValue(pscon.PKEY_AppUserModel_ID).GetValue():
        return False
    store.SetValue(pscon.PKEY_AppUserModel_ID, _string(APP_ID))
    file.Save(str(path), 1)
    return True


def repair_desktop(exe):
    # In-place updates skip the installer. Do not create missing shortcuts or
    # edit Explorer's private pins. Prior installers also used versioned links.
    for path in desktop().glob(NAME + '*.lnk'):
        if re.fullmatch(NAME + r'(?: \d+\.\d+\.\d+)?\.lnk', path.name, re.I):
            try:
                shortcut(path, exe)
            except Exception:
                # A read-only, broken or busy shortcut must not block the others.
                continue


def app_process(pid, profile):
    """The --app launch can forward to another PID using this exact profile."""
    import psutil
    proc = psutil.Process(pid)
    if proc.name().lower() != 'msedge.exe':
        return False
    args = proc.cmdline()
    return any(arg.startswith('--user-data-dir=') and Path(arg.split('=', 1)[1]) == profile
               for arg in args) and not any(arg.startswith('--type=') for arg in args)


def identify_window(hwnd, exe):
    from win32com.propsys import pscon, propsys
    store = propsys.SHGetPropertyStoreForWindow(hwnd, propsys.IID_IPropertyStore)
    # Write the ID last so the shell sees the launcher, never a temporary
    # loopback URL or an Edge command, when pinning the running window.
    for key, value in (
        (pscon.PKEY_AppUserModel_RelaunchCommand, f'"{exe}"'),
        (pscon.PKEY_AppUserModel_RelaunchDisplayNameResource, NAME),
        (pscon.PKEY_AppUserModel_RelaunchIconResource, f'{exe},0'),
        (pscon.PKEY_AppUserModel_ID, APP_ID),
    ):
        if store.GetValue(key).GetValue() != value:
            store.SetValue(key, _string(value))

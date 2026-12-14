"""Lớp mỏng ctypes cho Windows thật (kernel32, advapi32). Chỉ import trên Windows. Tên hàm khớp lớp giả trong tests để dùng chung.
Mọi hàm đặt argtypes/restype đầy đủ: không đặt thì HANDLE 64 bit bị cắt thành int 32 bit."""

import contextlib
import ctypes
import uuid
from ctypes import wintypes as w

INVALID = -1
ERROR_PIPE_CONNECTED = 535
JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE = 0x2000
JOB_OBJECT_LIMIT_BREAKAWAY_OK = 0x800  # chỉ tiến trình sinh với CREATE_BREAKAWAY_FROM_JOB mới thoát Job (tiến trình đổi bản, đợt 20)
JobObjectExtendedLimitInformation = 9
DACL_SECURITY_INFORMATION, SE_KERNEL_OBJECT, SDDL_REVISION_1 = 4, 6, 1
TOKEN_QUERY, TokenUser = 0x8, 1


class SECURITY_ATTRIBUTES(ctypes.Structure):
    _fields_ = [("nLength", w.DWORD), ("lpSecurityDescriptor", w.LPVOID), ("bInheritHandle", w.BOOL)]


class IO_COUNTERS(ctypes.Structure):
    _fields_ = [(n, ctypes.c_ulonglong) for n in ("a", "b", "c", "d", "e", "f")]


class BASIC_LIMIT(ctypes.Structure):
    _fields_ = [("PerProcessUserTimeLimit", ctypes.c_longlong), ("PerJobUserTimeLimit", ctypes.c_longlong), ("LimitFlags", w.DWORD),
                ("MinimumWorkingSetSize", ctypes.c_size_t), ("MaximumWorkingSetSize", ctypes.c_size_t), ("ActiveProcessLimit", w.DWORD),
                ("Affinity", ctypes.c_size_t), ("PriorityClass", w.DWORD), ("SchedulingClass", w.DWORD)]


class EXTENDED_LIMIT(ctypes.Structure):
    _fields_ = [("BasicLimitInformation", BASIC_LIMIT), ("IoInfo", IO_COUNTERS), ("ProcessMemoryLimit", ctypes.c_size_t),
                ("JobMemoryLimit", ctypes.c_size_t), ("PeakProcessMemoryUsed", ctypes.c_size_t), ("PeakJobMemoryUsed", ctypes.c_size_t)]


class TOKEN_USER(ctypes.Structure):
    _fields_ = [("Sid", w.LPVOID), ("Attributes", w.DWORD)]


class Win32:
    def __init__(self):
        k = self.k = ctypes.WinDLL("kernel32", use_last_error=True)
        a = self.a = ctypes.WinDLL("advapi32", use_last_error=True)
        H, P, D = w.HANDLE, ctypes.c_void_p, w.DWORD

        def kiểu(f, res, *args):
            f.restype, f.argtypes = res, list(args)

        kiểu(k.CreateNamedPipeW, H, w.LPCWSTR, D, D, D, D, D, D, P)
        kiểu(k.ConnectNamedPipe, w.BOOL, H, P)
        kiểu(k.DisconnectNamedPipe, w.BOOL, H)
        kiểu(k.FlushFileBuffers, w.BOOL, H)
        kiểu(k.ReadFile, w.BOOL, H, P, D, ctypes.POINTER(D), P)
        kiểu(k.WriteFile, w.BOOL, H, P, D, ctypes.POINTER(D), P)
        kiểu(k.CloseHandle, w.BOOL, H)
        kiểu(k.CreateJobObjectW, H, P, w.LPCWSTR)
        kiểu(k.SetInformationJobObject, w.BOOL, H, ctypes.c_int, P, D)
        kiểu(k.AssignProcessToJobObject, w.BOOL, H, H)
        kiểu(k.TerminateJobObject, w.BOOL, H, w.UINT)
        kiểu(k.GetCurrentProcess, H)
        kiểu(k.LocalFree, P, P)
        kiểu(a.ConvertStringSecurityDescriptorToSecurityDescriptorW, w.BOOL, w.LPCWSTR, D, ctypes.POINTER(P), P)
        kiểu(a.ConvertSecurityDescriptorToStringSecurityDescriptorW, w.BOOL, P, D, D, ctypes.POINTER(P), P)
        kiểu(a.ConvertSidToStringSidW, w.BOOL, P, ctypes.POINTER(P))
        kiểu(a.GetSecurityInfo, D, H, ctypes.c_int, D, P, P, P, P, ctypes.POINTER(P))
        kiểu(a.OpenProcessToken, w.BOOL, H, D, ctypes.POINTER(H))
        kiểu(a.GetTokenInformation, w.BOOL, H, ctypes.c_int, P, D, ctypes.POINTER(D))
        self._giu = []  # giữ bộ nhớ SD/SA sống cùng pipe

    # --- pipe ---
    def ConvertStringSecurityDescriptorToSecurityDescriptorW(self, sddl):
        """Trả SECURITY_ATTRIBUTES (đã trỏ tới SD) để đưa thẳng vào CreateNamedPipeW."""
        psd = ctypes.c_void_p()
        if not self.a.ConvertStringSecurityDescriptorToSecurityDescriptorW(sddl, SDDL_REVISION_1, ctypes.byref(psd), None):
            raise OSError(ctypes.get_last_error(), "khong_tao_duoc_dacl")
        sa = SECURITY_ATTRIBUTES(ctypes.sizeof(SECURITY_ATTRIBUTES), psd, False)
        self._giu.append((psd, sa))
        return sa

    def CreateNamedPipeW(self, ten, mo, che_do, toi_da, ra, vao, cho, sa):
        h = self.k.CreateNamedPipeW(ten, mo, che_do, toi_da, ra, vao, cho, ctypes.byref(sa))
        return INVALID if h in (None, INVALID, 0xFFFFFFFFFFFFFFFF) else h

    def ConnectNamedPipe(self, h):
        return bool(self.k.ConnectNamedPipe(h, None)) or ctypes.get_last_error() == ERROR_PIPE_CONNECTED

    def DisconnectNamedPipe(self, h):
        self.k.FlushFileBuffers(h)  # đợi phía kia đọc hết rồi mới ngắt, không thì mất dữ liệu chưa đọc
        self.k.DisconnectNamedPipe(h)

    def ReadFile(self, h, n):
        buf, da = ctypes.create_string_buffer(n), w.DWORD()
        return buf.raw[:da.value] if self.k.ReadFile(h, buf, n, ctypes.byref(da), None) else b""

    def WriteFile(self, h, du):
        da = w.DWORD()
        return bool(self.k.WriteFile(h, du, len(du), ctypes.byref(da), None)) and da.value == len(du)

    def CloseHandle(self, h):
        return self.k.CloseHandle(h)

    def sid_hien_tai(self):
        tok = w.HANDLE()
        if not self.a.OpenProcessToken(self.k.GetCurrentProcess(), TOKEN_QUERY, ctypes.byref(tok)):
            raise OSError(ctypes.get_last_error(), "khong_mo_token")
        try:
            n = w.DWORD()
            self.a.GetTokenInformation(tok, TokenUser, None, 0, ctypes.byref(n))
            buf = ctypes.create_string_buffer(n.value)
            if not self.a.GetTokenInformation(tok, TokenUser, buf, n, ctypes.byref(n)):
                raise OSError(ctypes.get_last_error(), "khong_doc_token")
            ps = ctypes.c_void_p()
            if not self.a.ConvertSidToStringSidW(TOKEN_USER.from_buffer(buf).Sid, ctypes.byref(ps)):
                raise OSError(ctypes.get_last_error(), "khong_doi_sid")
            try:
                return ctypes.wstring_at(ps.value)
            finally:
                self.k.LocalFree(ps)
        finally:
            self.k.CloseHandle(tok)

    def dacl_sddl(self, h):
        """Đọc lại DACL của một đối tượng nhân (pipe) bằng GetSecurityInfo, trả chuỗi SDDL (để kiểm 8-2)."""
        psd = ctypes.c_void_p()
        if self.a.GetSecurityInfo(h, SE_KERNEL_OBJECT, DACL_SECURITY_INFORMATION, None, None, None, None, ctypes.byref(psd)):
            raise OSError("khong_doc_dacl")
        try:
            ps = ctypes.c_void_p()
            if not self.a.ConvertSecurityDescriptorToStringSecurityDescriptorW(psd, SDDL_REVISION_1, DACL_SECURITY_INFORMATION, ctypes.byref(ps), None):
                raise OSError(ctypes.get_last_error(), "khong_doi_sddl")
            try:
                return ctypes.wstring_at(ps.value)
            finally:
                self.k.LocalFree(ps)
        finally:
            self.k.LocalFree(psd)

    # --- Job Object (luôn KILL_ON_JOB_CLOSE: đóng handle hoặc bot chết thì cả cây chết) ---
    def CreateJobObjectW(self, sa=None, ten=None):
        job = self.k.CreateJobObjectW(None, None)
        if not job:
            return None
        info = EXTENDED_LIMIT()
        info.BasicLimitInformation.LimitFlags = JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE | JOB_OBJECT_LIMIT_BREAKAWAY_OK
        if not self.k.SetInformationJobObject(job, JobObjectExtendedLimitInformation, ctypes.byref(info), ctypes.sizeof(info)):
            self.k.CloseHandle(job)
            return None
        return job

    def AssignProcessToJobObject(self, job, handle):
        return bool(self.k.AssignProcessToJobObject(job, handle))

    def TerminateJobObject(self, job, ma):
        return bool(self.k.TerminateJobObject(job, ma))

    def GetCurrentProcess(self):
        return self.k.GetCurrentProcess()

    def SetThreadExecutionState(self, co):
        return self.k.SetThreadExecutionState(co)


def _guid(chu):
    return (ctypes.c_ubyte * 16).from_buffer_copy(uuid.UUID(chu).bytes_le)


def _goi_com(doi_tuong, so, *doi):
    """Gọi hàm số `so` trong bảng hàm của đối tượng COM. Kiểu suy từ đối số: chữ/bộ đệm = LPWSTR, int = int, còn lại = con trỏ."""
    kieu = [w.LPCWSTR if isinstance(x, str) or getattr(x, "_type_", None) is ctypes.c_wchar else
            ctypes.c_int if isinstance(x, int) else ctypes.c_void_p for x in doi]
    bang = ctypes.cast(doi_tuong, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p)))[0]
    hr = ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, *kieu)(bang[so])(doi_tuong, *doi)
    if hr < 0:
        raise OSError(f"COM hàm {so} trả HRESULT 0x{hr & 0xFFFFFFFF:08X}")
    return hr


@contextlib.contextmanager
def lnk():
    """Một ShellLink mới. Trả goi(giao_dien, số hàm, *đối số): "link" = IShellLinkW, "tep" = IPersistFile của cùng đối tượng."""
    ole = ctypes.WinDLL("ole32")
    khoi_tao = ole.CoInitialize(None)
    link, tep = ctypes.c_void_p(), ctypes.c_void_p()
    try:
        hr = ole.CoCreateInstance(_guid("00021401-0000-0000-C000-000000000046"), None, 1,  # CLSID_ShellLink, trong tiến trình
                                  _guid("000214F9-0000-0000-C000-000000000046"), ctypes.byref(link))  # IID_IShellLinkW
        if hr < 0:
            raise OSError(f"CoCreateInstance trả HRESULT 0x{hr & 0xFFFFFFFF:08X}")
        _goi_com(link, 0, ctypes.byref(_guid("0000010B-0000-0000-C000-000000000046")), ctypes.byref(tep))  # QueryInterface IPersistFile
        yield lambda ten, so, *doi: _goi_com({"link": link, "tep": tep}[ten], so, *doi)
    finally:
        for p in (tep, link):
            p and _goi_com(p, 2)  # Release
        khoi_tao >= 0 and ole.CoUninitialize()

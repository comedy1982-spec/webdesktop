/* ECU-ALM Suite setup: one .exe = this program + the package zip appended to it.
 *
 * Run it and it unpacks the package into <folder>\ECU-ALM-Suite, puts a shortcut on the desktop and starts Start.bat.
 * Nothing else is touched: no registry, no admin rights, no download. To remove, delete the folder and the shortcut.
 *
 *   Setup.exe                 ask, unpack into %USERPROFILE%\ECU-ALM-Suite, shortcut, start
 *   Setup.exe "D:\Work"       the same into D:\Work\ECU-ALM-Suite
 *   Setup.exe /Y ["D:\Work"]  no question first, then the same (unattended install)
 *   Setup.exe /S ["D:\Work"]  no questions, no shortcut, no start (for scripts and tests); exit code 0 = unpacked
 *
 * Unpacking over an earlier copy replaces the programs and keeps the user's data: a file under Alm\projects\ that
 * already exists is left alone (the project databases), and accounts and settings are not in the package at all.
 *
 * Built with zlib's inflate and minizip's unzip (see make_setup_exe.py); every file's CRC is checked.
 */
#ifndef UNICODE
#define UNICODE
#endif
#ifndef _UNICODE
#define _UNICODE
#endif
#define COBJMACROS
#include <windows.h>
#include <shlobj.h>
#include <shellapi.h>
#include <stdio.h>
#include <wchar.h>
#include "unzip.h"
#include "iowin32.h"

#define TOP L"ECU-ALM-Suite"
#define KEEP "ECU-ALM-Suite/Alm/projects/"      /* existing files below this stay as they are */
#define MAXP 1024

static int silent = 0, yes = 0;

static int say(const wchar_t *text, UINT flags) {
    if (silent) { fwprintf(stderr, L"%ls\n", text); return IDOK; }
    return MessageBoxW(NULL, text, L"ECU-ALM Suite 설치", flags | MB_SETFOREGROUND);
}

static int fail(const wchar_t *what, const wchar_t *path) {
    wchar_t m[MAXP * 2];
    _snwprintf(m, MAXP * 2 - 1, L"%ls\n\n%ls\n\n설치를 멈췄습니다. 이미 풀린 파일은 그대로 있습니다.", what, path ? path : L""); m[MAXP * 2 - 1] = 0;
    say(m, MB_OK | MB_ICONERROR);
    return 1;
}

static int exists(const wchar_t *p) { return GetFileAttributesW(p) != INVALID_FILE_ATTRIBUTES; }

/* make every folder on the way to this file (p is \\?\X:\...\file) */
static void make_dirs(wchar_t *p) {
    for (wchar_t *c = p + 7; *c; c++) {
        if (*c == L'\\') { *c = 0; CreateDirectoryW(p, NULL); *c = L'\\'; }
    }
}

/* a name from the zip we are willing to write: below TOP, relative, no "..", no drive or stream colon */
static int safe_name(const char *n) {
    if (strncmp(n, "ECU-ALM-Suite/", 14) != 0) return 0;
    if (strstr(n, "..") || strchr(n, ':') || strchr(n, '\\') || strstr(n, "//")) return 0;
    return 1;
}

static void shortcut(const wchar_t *target_dir) {
    wchar_t desk[MAX_PATH], lnk[MAXP], bat[MAXP];
    IShellLinkW *sl = NULL; IPersistFile *pf = NULL;
    if (FAILED(SHGetFolderPathW(NULL, CSIDL_DESKTOPDIRECTORY, NULL, 0, desk))) return;
    _snwprintf(lnk, MAXP - 1, L"%ls\\ECU-ALM Suite.lnk", desk); lnk[MAXP - 1] = 0;
    _snwprintf(bat, MAXP - 1, L"%ls\\Start.bat", target_dir); bat[MAXP - 1] = 0;
    if (FAILED(CoInitialize(NULL))) return;
    if (SUCCEEDED(CoCreateInstance(&CLSID_ShellLink, NULL, CLSCTX_INPROC_SERVER, &IID_IShellLinkW, (void **)&sl))) {
        IShellLinkW_SetPath(sl, bat);
        IShellLinkW_SetWorkingDirectory(sl, target_dir);
        IShellLinkW_SetDescription(sl, L"Web Desktop + ECU ALM + AllInOneDesign + AllInOneCode");
        if (SUCCEEDED(IShellLinkW_QueryInterface(sl, &IID_IPersistFile, (void **)&pf))) {
            IPersistFile_Save(pf, lnk, TRUE);
            IPersistFile_Release(pf);
        }
        IShellLinkW_Release(sl);
    }
    CoUninitialize();
}

int wmain(int argc, wchar_t **argv) {
    wchar_t self[MAXP], parent[MAXP] = L"", target[MAXP], msg[MAXP * 3];
    for (int i = 1; i < argc; i++) {
        if (!_wcsicmp(argv[i], L"/S") || !_wcsicmp(argv[i], L"-S")) silent = 1;
        else if (!_wcsicmp(argv[i], L"/Y") || !_wcsicmp(argv[i], L"-Y")) yes = 1;
        else { wcsncpy(parent, argv[i], MAXP - 1); parent[MAXP - 1] = 0; }
    }
    if (!GetModuleFileNameW(NULL, self, MAXP)) return fail(L"이 실행 파일의 위치를 알 수 없습니다.", NULL);
    if (!parent[0]) {
        if (!GetEnvironmentVariableW(L"USERPROFILE", parent, MAXP)) return fail(L"사용자 폴더(USERPROFILE)를 찾을 수 없습니다. 설치할 폴더를 인수로 주세요.", NULL);
    } else {
        wchar_t full[MAXP];
        if (!GetFullPathNameW(parent, MAXP, full, NULL)) return fail(L"설치할 폴더 경로가 올바르지 않습니다.", parent);
        wcscpy(parent, full);
    }
    size_t pl = wcslen(parent);
    while (pl > 3 && parent[pl - 1] == L'\\') parent[--pl] = 0;
    _snwprintf(target, MAXP - 1, L"%ls%ls%ls", parent, parent[pl - 1] == L'\\' ? L"" : L"\\", TOP); target[MAXP - 1] = 0;
    if (wcslen(target) > 120) return fail(L"설치 경로가 너무 깁니다 (120자 이하). 더 짧은 폴더를 인수로 주세요.  예: Setup.exe \"C:\\Work\"", target);

    int update = exists(target);
    _snwprintf(msg, MAXP * 3 - 1,
               update ? L"이미 설치된 폴더가 있습니다.\n\n    %ls\n\n프로그램을 새 버전으로 바꿉니다. 프로젝트 데이터(Alm\\projects), 계정, 설정은 그대로 둡니다.\n"
                        L"실행 중인 Web Desktop(검은 창)이 있으면 먼저 닫아 주세요.\n\n계속할까요?"
                      : L"ECU-ALM Suite 를 아래 폴더에 풀고 바로 실행합니다.\n\n    %ls\n\n"
                        L"Web Desktop · ECU ALM · AllInOneDesign · AllInOneCode 와 Python 이 들어 있습니다.\n"
                        L"관리자 권한, 인터넷, 따로 설치할 것은 없습니다. 지우려면 이 폴더만 삭제하면 됩니다.\n\n계속할까요?",
               target);
    msg[MAXP * 3 - 1] = 0;
    if (!yes && say(msg, MB_OKCANCEL | MB_ICONINFORMATION) != IDOK) return 2;

    zlib_filefunc64_def ff;
    fill_win32_filefunc64W(&ff);
    unzFile z = unzOpen2_64(self, &ff);
    if (!z) return fail(L"설치 파일 안의 묶음을 열 수 없습니다. 파일이 끝까지 받아지지 않았을 수 있습니다. 다시 받아 주세요.", self);
    unz_global_info64 gi;
    if (unzGetGlobalInfo64(z, &gi) != UNZ_OK || gi.number_entry == 0) return fail(L"설치 파일 안의 묶음이 비어 있거나 손상되었습니다.", self);

    printf("ECU-ALM Suite setup\n  %llu files  ->  %ls\n", (unsigned long long)gi.number_entry, target);
    static char buf[1 << 16];
    char name[MAXP];
    wchar_t wname[MAXP], out[MAXP * 2];
    unsigned long long done = 0, kept = 0;
    int r = unzGoToFirstFile(z);
    while (r == UNZ_OK) {
        unz_file_info64 fi;
        if (unzGetCurrentFileInfo64(z, &fi, name, MAXP - 1, NULL, 0, NULL, 0) != UNZ_OK) return fail(L"묶음 목록을 읽을 수 없습니다.", self);
        name[MAXP - 1] = 0;
        size_t nl = strlen(name);
        if (!MultiByteToWideChar(CP_UTF8, 0, name, -1, wname, MAXP)) return fail(L"파일 이름을 읽을 수 없습니다.", self);
        if (!safe_name(name)) return fail(L"묶음에 받아들일 수 없는 경로가 있습니다.", wname);
        for (wchar_t *c = wname; *c; c++) if (*c == L'/') *c = L'\\';
        _snwprintf(out, MAXP * 2 - 1, L"\\\\?\\%ls\\%ls", parent, wname); out[MAXP * 2 - 1] = 0;
        if (pl == 3 && parent[2] == L'\\') _snwprintf(out, MAXP * 2 - 1, L"\\\\?\\%ls%ls", parent, wname);     /* drive root: X:\ */
        if (nl && name[nl - 1] == '/') {
            make_dirs(out); CreateDirectoryW(out, NULL);
        } else if (update && !strncmp(name, KEEP, strlen(KEEP)) && exists(out)) {
            kept++;
        } else {
            make_dirs(out);
            if (unzOpenCurrentFile(z) != UNZ_OK) return fail(L"묶음의 파일을 열 수 없습니다.", wname);
            HANDLE h = CreateFileW(out, GENERIC_WRITE, 0, NULL, CREATE_ALWAYS, FILE_ATTRIBUTE_NORMAL, NULL);
            if (h == INVALID_HANDLE_VALUE)
                return fail(L"파일을 쓸 수 없습니다. Web Desktop 이 실행 중이면 닫고 다시 실행해 주세요. 디스크 공간과 폴더 쓰기 권한도 확인하세요.", out + 4);
            int n;
            while ((n = unzReadCurrentFile(z, buf, sizeof buf)) > 0) {
                DWORD w;
                if (!WriteFile(h, buf, (DWORD)n, &w, NULL) || w != (DWORD)n) { CloseHandle(h); return fail(L"파일을 쓰다가 실패했습니다 (디스크 공간을 확인하세요).", out + 4); }
            }
            CloseHandle(h);
            if (n < 0 || unzCloseCurrentFile(z) != UNZ_OK) { DeleteFileW(out); return fail(L"파일이 손상되었습니다 (CRC 불일치). 설치 파일을 다시 받아 주세요.", wname); }
        }
        if (++done % 500 == 0) { printf("\r  %llu / %llu", done, (unsigned long long)gi.number_entry); fflush(stdout); }
        r = unzGoToNextFile(z);
    }
    unzClose(z);
    if (r != UNZ_END_OF_LIST_OF_FILE || done != gi.number_entry) return fail(L"묶음을 끝까지 읽지 못했습니다. 설치 파일을 다시 받아 주세요.", self);
    printf("\r  %llu / %llu  done", done, (unsigned long long)gi.number_entry);
    if (kept) printf("  (%llu project files kept)", kept);
    printf("\n");
    if (silent) return 0;

    shortcut(target);
    wchar_t bat[MAXP];
    _snwprintf(bat, MAXP - 1, L"%ls\\Start.bat", target); bat[MAXP - 1] = 0;
    if ((INT_PTR)ShellExecuteW(NULL, L"open", bat, NULL, target, SW_SHOWNORMAL) <= 32) {
        _snwprintf(msg, MAXP * 3 - 1, L"설치는 끝났습니다. 아래 파일을 직접 실행해 주세요.\n\n%ls", bat); msg[MAXP * 3 - 1] = 0;
        say(msg, MB_OK | MB_ICONINFORMATION);
    }
    return 0;
}

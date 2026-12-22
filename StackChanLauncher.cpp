// Entry point for the Windows ZIP. Source checkouts start at tools/stackchan_app.py.
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <filesystem>
#include <string>

int WINAPI wWinMain(HINSTANCE, HINSTANCE, PWSTR, int) {
    wchar_t executable[32768];
    const DWORD length = GetModuleFileNameW(nullptr, executable, 32768);
    if (!length || length >= 32768) {
        MessageBoxW(nullptr, L"StackChan.exe の場所を確認できません。", L"StackChan", MB_OK | MB_ICONERROR);
        return 1;
    }
    const auto root = std::filesystem::path(executable).parent_path();
    const auto python = root / L"tools" / L"python" / L"pythonw.exe";
    const auto app = root / L"tools" / L"stackchan_app.py";
    if (GetFileAttributesW(python.c_str()) == INVALID_FILE_ATTRIBUTES ||
        GetFileAttributesW(app.c_str()) == INVALID_FILE_ATTRIBUTES) {
        MessageBoxW(nullptr, L"同梱ファイルが見つかりません。ZIPをすべて展開し、フォルダ内の StackChan.exe を開いてください。",
                    L"StackChan", MB_OK | MB_ICONERROR);
        return 1;
    }

    // Both arguments are existing file paths, which cannot contain a quotation mark.
    auto command = L"\"" + python.wstring() + L"\" -I -B -X utf8 \"" + app.wstring() + L"\"";
    STARTUPINFOW startup{};
    startup.cb = sizeof(startup);
    PROCESS_INFORMATION child{};
    if (!CreateProcessW(python.c_str(), command.data(), nullptr, nullptr, FALSE, 0, nullptr,
                        root.c_str(), &startup, &child)) {
        MessageBoxW(nullptr, L"StackChan を起動できませんでした。同梱ファイルを確認してください。",
                    L"StackChan", MB_OK | MB_ICONERROR);
        return 1;
    }
    CloseHandle(child.hThread);
    CloseHandle(child.hProcess);
    return 0;
}

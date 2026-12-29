// SPDX-License-Identifier: GPL-2.0-only
#include "core.hpp"
#include <commctrl.h>
#include <shobjidl.h>
#include <shellapi.h>
#include <memory>

using namespace padselect;
using W = std::wstring;
namespace {
constexpr int WIDTH = 684, HEIGHT = 490, CHOOSE = 101, EXPORT = 102, OPEN = 103;
constexpr COLORREF navy = RGB(17,43,63), ink = RGB(25,46,61), faint = RGB(67,89,105);
constexpr COLORREF green = RGB(6,103,78), red = RGB(158,56,36), line = RGB(214,225,231);
constexpr COLORREF amber = RGB(138,72,0);
HWND src, dst, hashBox, choose, create, openDir;
HFONT normal, bold, big, mono;
int dpi = 96;
Kind kind = Kind::unknown;
Path input, saved;
std::string selectedSha;
W status = L"ファイル全体の SHA-256 を確認し、未知の版では対象処理も照合します。";
COLORREF stateColor = faint;
int px(int n) { return MulDiv(n, dpi, 96); }

bool trialMode() {
    return kind == Kind::compatible || kind == Kind::compatible_modified;
}

const wchar_t* exportTitle() {
    switch (kind) {
    case Kind::compatible:          return L"試験適用…";
    case Kind::compatible_modified: return L"復元候補を作成…";
    case Kind::modified:            return L"原本を復元…";
    default:                        return L"パッチを作成…";
    }
}

bool confirmTrial(HWND w) {
    W message = kind == Kind::compatible_modified ?
        L"パッチ部分を戻して、適用前のファイルの候補を作成しますか？\n"
        L"元のファイルや公式配布版との一致は保証できません。" :
        L"この m3nu.bin のコピーにパッチを試験適用しますか？\n"
        L"照合対象の処理と位置は一致していますが、ファイル全体は未知の版です。";
    message += L"\n\n破損や、ファームウェア・付属モジュールとの不整合は判定できません。"
               L"起動できない、またはセーブデータを失うおそれがあります。\n\n"
               L"PC 上に出力し、バックアップを取ってから予備 SD で試してください。";
    return MessageBoxW(w, message.c_str(), L"PadSelect  |  未確認版の出力",
                       MB_YESNO | MB_ICONWARNING | MB_DEFBUTTON2) == IDYES;
}

W widen(const std::string& text) {
    int n = MultiByteToWideChar(CP_UTF8, 0, text.data(), int(text.size()), nullptr, 0);
    W wide(n, 0);
    if (n > 0) MultiByteToWideChar(CP_UTF8, 0, text.data(), int(text.size()), wide.data(), n);
    return wide;
}
void ensureCOM(HRESULT hr) { ensure(SUCCEEDED(hr), "選択画面を開けませんでした。"); }
template <typename T> struct Object {
    T* ptr = nullptr;
    ~Object() { if (ptr) ptr->Release(); }
    T* operator->() { return ptr; }
};
Path browse(HWND owner, bool folder) {
    Object<IFileOpenDialog> d;
    ensureCOM(CoCreateInstance(CLSID_FileOpenDialog, nullptr, CLSCTX_INPROC_SERVER,
                               IID_PPV_ARGS(&d.ptr)));
    DWORD options = FOS_FORCEFILESYSTEM | FOS_PATHMUSTEXIST | FOS_NOCHANGEDIR |
                    FOS_DONTADDTORECENT | FOS_NODEREFERENCELINKS;
    if (folder) {
        options |= FOS_PICKFOLDERS;
        ensureCOM(d->SetTitle(L"PC 上の出力先を選択してください（SD カードは選ばないでください）"));
        ensureCOM(d->SetOkButtonLabel(L"ここに新規作成"));
    } else {
        options |= FOS_FILEMUSTEXIST;
        const COMDLG_FILTERSPEC filter[] = {{L"SD2SNES+ Mk.III (m3nu.bin)",L"m3nu.bin"},
                                            {L"バイナリ (*.bin)",L"*.bin"}};
        ensureCOM(d->SetFileTypes(2, filter));
        ensureCOM(d->SetTitle(L"PC 上の sd2snes フォルダーから m3nu.bin を選択"));
    }
    ensureCOM(d->SetOptions(options));
    HRESULT hr = d->Show(owner);
    if (hr == HRESULT_FROM_WIN32(ERROR_CANCELLED)) return {};
    ensureCOM(hr);
    Object<IShellItem> result;
    ensureCOM(d->GetResult(&result.ptr));
    PWSTR raw = nullptr;
    ensureCOM(result->GetDisplayName(SIGDN_FILESYSPATH, &raw));
    std::unique_ptr<wchar_t, decltype(&CoTaskMemFree)> holder(raw, &CoTaskMemFree);
    return Path(raw);
}

HFONT font(int height, int weight, const wchar_t* family = L"Yu Gothic UI") {
    return CreateFontW(-px(height), 0,0,0, weight, FALSE,FALSE,FALSE, DEFAULT_CHARSET,
        OUT_DEFAULT_PRECIS, CLIP_DEFAULT_PRECIS, CLEARTYPE_QUALITY, DEFAULT_PITCH, family);
}
void fill(HDC dc, int x, int y, int w, int h, COLORREF color) {
    RECT rect{px(x),px(y),px(x+w),px(y+h)};
    SetDCBrushColor(dc, color);
    FillRect(dc, &rect, static_cast<HBRUSH>(GetStockObject(DC_BRUSH)));
}
void label(HDC dc, int x, int y, int w, int h, const W& text, HFONT face, COLORREF color) {
    RECT rect{px(x),px(y),px(x+w),px(y+h)};
    auto old = SelectObject(dc, face);
    SetTextColor(dc, color);
    DrawTextW(dc, text.c_str(), -1, &rect, DT_SINGLELINE|DT_VCENTER|DT_NOPREFIX|DT_END_ELLIPSIS);
    SelectObject(dc, old);
}
void paint(HWND w) {
    PAINTSTRUCT ps;
    HDC dc = BeginPaint(w, &ps);
    SetBkMode(dc, TRANSPARENT);
    fill(dc,0,0,WIDTH,HEIGHT,RGB(255,255,255));
    fill(dc,0,0,WIDTH,84,navy);
    fill(dc,26,21,4,43,RGB(92,217,190));
    label(dc,44,12,516,35,L"ステート操作の 1P・2P 選択と PC 連携",big,RGB(255,255,255));
    label(dc,45,45,515,26,L"SD2SNES+ Mk.III    /    パッチ v0.1.1    /    P2SLOT01",normal,RGB(201,225,237));
    label(dc,580,26,90,30,L"v0.1.2",bold,RGB(174,234,222));
    label(dc,26,99,624,24,L"1    PC 上の m3nu.bin を選択して照合",bold,ink);
    label(dc,26,168,635,25,status,bold,stateColor);
    label(dc,26,200,80,26,L"SHA-256",normal,faint);
    fill(dc,26,243,632,1,line);
    label(dc,26,258,632,24,L"2    PC 上の新規フォルダーに出力",bold,ink);
    W desc = L"公式 v3.1 以外は、対象処理と位置が一致した場合に限り試験できます。";
    if (!saved.empty()) desc = trialMode()
        ? L"出力完了。逆変換と書き込みを確認しました。実機での動作は未確認です。"
        : L"出力完了。書き込み後の SHA-256 と逆変換を確認しました。";
    else if (kind == Kind::stock) desc = L"変更版（patched）と原本のコピー（original）を作成します。";
    else if (kind == Kind::modified) desc = L"この版は適用済みです。原本のコピー（original）だけを復元します。";
    else if (kind == Kind::compatible) desc = L"確認後、試験版（patched）と入力の控え（original）を作成します。";
    else if (kind == Kind::compatible_modified) desc = L"パッチ部分だけを戻します。復元候補（original）が公式版かは判定できません。";
    label(dc,26,285,634,23,desc,normal,trialMode()?amber:(saved.empty()?faint:green));
    fill(dc,0,413,WIDTH,77,RGB(255,246,227));
    label(dc,26,421,635,24,trialMode()
        ? L"未確認版    ファイルの破損や他のモジュールとの不整合は判定できません。"
        : L"非公式ツールです。原本の上書きや SD カードへの自動転送は行いません。",bold,amber);
    label(dc,26,449,635,23,L"PC 上で作業し、SD の内容をバックアップしてから予備の SD カードで試してください。",normal,RGB(100,69,31));
    EndPaint(w, &ps);
}
HWND child(HWND parent, const wchar_t* cls, const wchar_t* text, int id,
           int x,int y,int width,int height,DWORD style) {
    HWND h = CreateWindowExW(id ? 0 : WS_EX_CLIENTEDGE, cls, text,
        WS_CHILD|WS_VISIBLE|WS_TABSTOP|style,px(x),px(y),px(width),px(height),
        parent, reinterpret_cast<HMENU>(INT_PTR(id)),GetModuleHandleW(nullptr),nullptr);
    SendMessageW(h,WM_SETFONT,reinterpret_cast<WPARAM>(normal),TRUE);
    if (!id) SendMessageW(h, EM_SETMARGINS, EC_LEFTMARGIN|EC_RIGHTMARGIN,MAKELPARAM(px(5),px(5)));
    return h;
}
void refresh(HWND w) {
    SetWindowTextW(src,input.c_str());
    SetWindowTextW(hashBox,widen(selectedSha).c_str());
    SetWindowTextW(dst,saved.c_str());
    SetWindowTextW(create,exportTitle());
    EnableWindow(create,kind!=Kind::unknown && saved.empty());
    EnableWindow(openDir,!saved.empty());
    InvalidateRect(w,nullptr,FALSE);
}
void command(HWND w, int id) {
    if (id == CHOOSE) {
        Path p = browse(w,false);
        if (p.empty()) return;
        input = p; kind = Kind::unknown; saved.clear(); selectedSha.clear();
        const auto image = read(input);
        selectedSha = sha(image);
        kind = inspect_image(image);
        stateColor = trialMode() ? amber : green;
        switch (kind) {
        case Kind::stock: status = L"照合済み    公式 v3.1 と一致"; break;
        case Kind::modified: status = L"照合済み    公式 v3.1 にパッチ v0.1.1 適用済み"; break;
        case Kind::compatible: status = L"未確認版    全体の SHA-256 は不一致。対象処理と位置は一致"; break;
        case Kind::compatible_modified: status = L"未確認版    パッチ v0.1.1 適用済みのパターンに一致"; break;
        default: throw Error{"対応できない m3nu.bin です。"};
        }
        refresh(w);
        SetFocus(create);
    } else if (id == EXPORT && kind!=Kind::unknown && saved.empty()) {
        if (trialMode() && !confirmTrial(w)) return;
        Path parent = browse(w,true);
        if (parent.empty()) return;
        saved = export_copy(input,parent,kind,selectedSha);
        refresh(w);
        SetFocus(openDir);
    } else if (id == OPEN && !saved.empty()) {
        ensure(INT_PTR(ShellExecuteW(w,L"open",saved.c_str(),nullptr,nullptr,SW_SHOWNORMAL)) > 32,
               "フォルダーを開けません。表示されたパスを確認してください。");
    }
}
void show_error(HWND w, int cmd, const W& error) {
    W message = error;
    if (cmd!=OPEN) {
        kind = Kind::unknown;
        stateColor = red;
        status = cmd==EXPORT?L"出力を中止しました。入力を再選択してください。":error;
        if (cmd==EXPORT) message += L"\n\nINCOMPLETE- で始まるフォルダーが残った場合は使用しないでください。";
        refresh(w);
        SetFocus(choose);
    }
    MessageBoxW(w,message.c_str(),L"Plus31 Pad Select",MB_OK|MB_ICONWARNING);
}
LRESULT CALLBACK windowProc(HWND w, UINT msg, WPARAM wp, LPARAM lp) {
    switch(msg) {
    case WM_CREATE:
        normal=font(15,FW_NORMAL); bold=font(17,FW_BOLD); big=font(24,FW_BOLD);
        mono=font(14,FW_NORMAL,L"Consolas");
        choose=child(w,L"BUTTON",L"ファイルを選択…",CHOOSE,503,129,155,33,BS_PUSHBUTTON);
        src=child(w,L"EDIT",L"",0,26,131,465,29,ES_READONLY|ES_AUTOHSCROLL);
        hashBox=child(w,L"EDIT",L"",0,103,199,555,28,ES_READONLY|ES_AUTOHSCROLL);
        SendMessageW(hashBox,WM_SETFONT,reinterpret_cast<WPARAM>(mono),TRUE);
        create=child(w,L"BUTTON",L"パッチを作成…",EXPORT,26,316,195,36,BS_PUSHBUTTON);
        openDir=child(w,L"BUTTON",L"出力先を開く",OPEN,232,316,158,36,BS_PUSHBUTTON);
        dst=child(w,L"EDIT",L"",0,26,365,632,29,ES_READONLY|ES_AUTOHSCROLL);
        if (!src||!hashBox||!dst||!create||!openDir||!choose) return -1;
        refresh(w);
        return 0;
    case WM_PAINT: paint(w); return 0;
    case WM_ERASEBKGND: return 1;
    case WM_COMMAND:
        if (HIWORD(wp)==BN_CLICKED) {
            int cmd=LOWORD(wp);
            if (cmd==IDOK) {
                HWND h=GetFocus();
                if (h==choose || h==create || h==openDir) cmd=GetDlgCtrlID(h);
            }
            if (cmd!=CHOOSE && cmd!=EXPORT && cmd!=OPEN) return 0;
            try { command(w,cmd); }
            catch (const Error& e) { show_error(w,cmd,widen(e.message)); }
            catch (const fs::filesystem_error& e) {
                show_error(w,cmd,L"ファイル操作に失敗しました。パスの長さとアクセス権を確認してください。\nエラー番号 " + std::to_wstring(e.code().value()));
            }
            catch (...) { show_error(w,cmd,L"処理を中止しました。ファイルと空き容量を確認してください。"); }
        }
        return 0;
    case WM_DESTROY:
        for (auto h : {normal,bold,big,mono}) DeleteObject(h);
        PostQuitMessage(0); return 0;
    }
    return DefWindowProcW(w,msg,wp,lp);
}
} // namespace

int WINAPI wWinMain(HINSTANCE h, HINSTANCE, PWSTR, int show) {
    HRESULT hr=CoInitializeEx(nullptr,COINIT_APARTMENTTHREADED|COINIT_DISABLE_OLE1DDE);
    if (FAILED(hr)) return 1;
    INITCOMMONCONTROLSEX ic{sizeof(ic),ICC_STANDARD_CLASSES}; InitCommonControlsEx(&ic);
    WNDCLASSW cls{};
    cls.hInstance=h; cls.lpfnWndProc=windowProc;
    cls.hCursor=LoadCursorW(nullptr,IDC_ARROW);
    cls.hIcon=LoadIconW(nullptr,IDI_APPLICATION);
    cls.lpszClassName=L"Plus31PadSelect";
    if (!RegisterClassW(&cls)) return 2;
    auto dc=GetDC(nullptr);
    dpi=GetDeviceCaps(dc,LOGPIXELSX); ReleaseDC(nullptr,dc);
    RECT area{}; SystemParametersInfoW(SPI_GETWORKAREA,0,&area,0);
    int aw=area.right-area.left, ah=area.bottom-area.top;
    dpi=std::min({dpi, (aw-24)*96/WIDTH, (ah-80)*96/HEIGHT});
    dpi=std::max(dpi,72);
    DWORD style=WS_CAPTION|WS_SYSMENU|WS_MINIMIZEBOX|WS_CLIPCHILDREN;
    RECT r{0,0,px(WIDTH),px(HEIGHT)}; AdjustWindowRect(&r,style,FALSE);
    int ww=r.right-r.left,hh=r.bottom-r.top;
    auto w=CreateWindowExW(WS_EX_CONTROLPARENT,cls.lpszClassName,L"PadSelect パッチャー v0.1.2  |  SD2SNES+ Mk.III",
                          style,area.left+(aw-ww)/2,area.top+(ah-hh)/2,ww,hh,
                          nullptr,nullptr,h,nullptr);
    if (!w) return 3;
    ShowWindow(w,show); UpdateWindow(w); SetFocus(choose);
    MSG msg{};
    while(GetMessageW(&msg,nullptr,0,0)>0) {
        if (!IsDialogMessageW(w,&msg)) { TranslateMessage(&msg); DispatchMessageW(&msg); }
    }
    CoUninitialize(); return int(msg.wParam);
}

#define UNICODE
#define _WIN32_WINNT 0x0A00
#include <windows.h>

// One non-activating window per control. Touch pointers have independent capture.
typedef struct {
    LPCWSTR label;
    int column, row;
    WORD scan;
    COLORREF color;
    HWND window;
    UINT finger;
    BOOL pressed, pending;
    DWORD since;
} Key;
#define BLUE RGB(29,66,106)
static Key keys[] = {
    {L"ESC",0,1,1,RGB(127,43,50)}, {L"RESET",1,1,0x13,BLUE},
    {L"LEFT",0,0,0x14b,BLUE}, {L"RIGHT",1,0,0x14d,BLUE},
    {L"ENTER",-3,0,0x1c,RGB(14,106,143)}, {L"SPACE",-2,1,0x39,BLUE},
    {L"NITRO",-1,1,0x1d,RGB(165,87,13)}, {L"DOWN",-2,0,0x150,RGB(143,42,49)},
    {L"GAS / UP",-1,0,0x148,RGB(14,108,71)}, {L"CLOSE",3,1,0,RGB(51,53,64)}
};
#define COUNT (sizeof(keys)/sizeof(keys[0]))
#ifndef PAD_TEST
static DWORD target;
static HANDLE game;
#endif
static HANDLE logFile;
static HFONT font;
static BOOL visible;
#ifdef PAD_TEST
static HWND original;
static int balance;
#endif

static void note(const char *s){
    DWORD n;
    if(logFile && logFile!=INVALID_HANDLE_VALUE) WriteFile(logFile,s,lstrlenA(s),&n,NULL);
}
static BOOL active(void){
#ifdef PAD_TEST
    return GetForegroundWindow()==original;
#else
    DWORD id=0;
    HWND w=GetForegroundWindow();
    GetWindowThreadProcessId(w,&id);
    return id==target && !IsIconic(w) && WaitForSingleObject(game,0)==WAIT_TIMEOUT;
#endif
}
static BOOL sendKey(Key *k,BOOL up){
#ifdef PAD_TEST
    balance+=up?-1:1;
#else
    INPUT in={0};
    in.type=INPUT_KEYBOARD;
    in.ki.wScan=k->scan&255;
    in.ki.dwFlags=KEYEVENTF_SCANCODE | (k->scan>255?KEYEVENTF_EXTENDEDKEY:0) | (up?KEYEVENTF_KEYUP:0);
    if(!up && !active())return FALSE;
    if(SendInput(1,&in,sizeof(in))!=1){note("input error\r\n");return FALSE;}
#endif
    k->pressed=!up;
    InvalidateRect(k->window,NULL,FALSE);
    return TRUE;
}
static void release(Key *k,BOOL immediate){
    k->finger=0;
    k->pending=k->pressed;
    // A short tap must span an input poll in the game.
    if(k->pressed && (immediate || GetTickCount()-k->since>=110) && sendKey(k,TRUE))
        k->pending=FALSE;
}
static void down(Key *k,UINT id){
    if(!visible || !active() || k->finger)return;
    if(!k->scan){PostQuitMessage(0);return;}
    if(!k->pressed && !sendKey(k,FALSE))return;
    k->since=GetTickCount();
    k->pending=FALSE;
    k->finger=id;
}
static LRESULT CALLBACK proc(HWND w,UINT m,WPARAM wp,LPARAM lp){
    if(m==WM_MOUSEACTIVATE)return MA_NOACTIVATE;
    if(m==WM_POINTERACTIVATE)return PA_NOACTIVATE;
    if(m==WM_CLOSE){PostQuitMessage(0);return 0;}
    Key *k=(Key*)GetWindowLongPtrW(w,GWLP_USERDATA);
    if(!k)return DefWindowProcW(w,m,wp,lp);
    UINT id=GET_POINTERID_WPARAM(wp);
    switch(m){
    case WM_POINTERDOWN: down(k,id);return 0;
    case WM_POINTERUPDATE:
        if(k->finger==id && IS_POINTER_CANCELED_WPARAM(wp))release(k,TRUE);
        return 0;
    case WM_POINTERUP: case WM_POINTERCAPTURECHANGED:
        if(k->finger==id)release(k,FALSE);
        return 0;
    case WM_CANCELMODE: release(k,TRUE);return 0;
    case WM_PAINT:{
        PAINTSTRUCT ps;
        HDC dc=BeginPaint(w,&ps);
        RECT r;GetClientRect(w,&r);
        HBRUSH b=CreateSolidBrush(k->pressed?RGB(0,155,195):k->color);
        FillRect(dc,&r,b);DeleteObject(b);
        FrameRect(dc,&r,GetStockObject(WHITE_BRUSH));
        SetTextColor(dc,RGB(255,255,255));SetBkMode(dc,TRANSPARENT);
        HGDIOBJ old=SelectObject(dc,font);
        DrawTextW(dc,k->label,-1,&r,DT_CENTER|DT_VCENTER|DT_SINGLELINE);
        SelectObject(dc,old);EndPaint(w,&ps);return 0;
    }}
    return DefWindowProcW(w,m,wp,lp);
}
static BOOL display(BOOL show){
    visible=show;
    for(unsigned i=0;i<COUNT;i++){
        Key *k=keys+i;
        if(!show)release(k,TRUE);
        if(!SetWindowPos(k->window,HWND_TOPMOST,0,0,0,0,SWP_NOACTIVATE|SWP_NOMOVE|SWP_NOSIZE|
                        (show?SWP_SHOWWINDOW:SWP_HIDEWINDOW)))return FALSE;
    }
    note(show?"shown\r\n":"hidden\r\n");
    return TRUE;
}
static DWORD run(void){
#ifdef PAD_TEST
    original=GetForegroundWindow();
    if(!original)return 10;
#else
    WCHAR exe[MAX_PATH],path[MAX_PATH];
    DWORD size=MAX_PATH;
    WCHAR *p=GetCommandLineW();
    if(*p=='"'){p++;while(*p && *p!='"')p++;if(*p)p++;}
    else while(*p && *p!=' ')p++;
    while(*p==' ')p++;
    while(*p>='0' && *p<='9')target=target*10+(*p++-'0');
    if(*p || !target)return 11;
    game=OpenProcess(SYNCHRONIZE|PROCESS_QUERY_LIMITED_INFORMATION,FALSE,target);
    if(!game || !QueryFullProcessImageNameW(game,0,path,&size))return 12;
    DWORD n=GetModuleFileNameW(NULL,exe,MAX_PATH);
    if(!n || n>=MAX_PATH)return 13;
    while(n && exe[n-1]!='\\')n--;
    if(!n || n+14>=MAX_PATH)return 14;
    lstrcpyW(exe+n,L"FlatOut2.exe");
    if(lstrcmpiW(exe,path))return 15;
    logFile=CreateFileW(L"touch.log",GENERIC_WRITE,FILE_SHARE_READ,NULL,CREATE_NEW,0,NULL);
    if(logFile==INVALID_HANDLE_VALUE)return 16;
    note("ready\r\n");
#endif
    SetProcessDpiAwarenessContext(DPI_AWARENESS_CONTEXT_PER_MONITOR_AWARE_V2);
    WNDCLASSW wc={0};wc.hInstance=GetModuleHandleW(NULL);wc.lpfnWndProc=proc;wc.lpszClassName=L"ElishFo2Touch";
    if(!RegisterClassW(&wc))return 17;
    int width=GetSystemMetrics(SM_CXSCREEN),height=GetSystemMetrics(SM_CYSCREEN);
    int unit=min(width/8,height/5),gap=unit/15;
    font=CreateFontW(-unit/7,0,0,0,700,0,0,0,DEFAULT_CHARSET,0,0,0,0,L"Segoe UI");
    for(unsigned i=0;i<COUNT;i++){
        Key *k=keys+i;
        int x=(k->column<0?width-gap:gap)+unit*k->column;
        int y=height-gap-unit*(k->row?14:8)/10;
        k->window=CreateWindowExW(WS_EX_NOACTIVATE|WS_EX_TOOLWINDOW|WS_EX_LAYERED|WS_EX_TOPMOST,
            wc.lpszClassName,k->label,WS_POPUP,x,y,unit-gap,(k->row?6:8)*unit/10-gap,NULL,NULL,wc.hInstance,NULL);
        if(!k->window)return 18;
        SetWindowLongPtrW(k->window,GWLP_USERDATA,(LONG_PTR)k);
#ifdef PAD_TEST
        BYTE opacity=0;
#else
        BYTE opacity=188;
#endif
        if(!SetLayeredWindowAttributes(k->window,0,opacity,LWA_ALPHA))return 19;
    }
#ifdef PAD_TEST
    if(!display(TRUE) || !active())return 20;
    HWND w=keys[2].window;
    if(SendMessageW(w,WM_POINTERACTIVATE,0,0)!=PA_NOACTIVATE ||
       SendMessageW(w,WM_MOUSEACTIVATE,0,0)!=MA_NOACTIVATE)return 21;
    SendMessageW(w,WM_POINTERDOWN,1,0);
    SendMessageW(keys[8].window,WM_POINTERDOWN,2,0);
    if(balance!=2 || !active())return 22;
    SendMessageW(w,WM_POINTERCAPTURECHANGED,1,0);
    if(keys[2].finger || !display(FALSE) || balance || !active())return 23;
    down(keys,1);return balance?24:0;
#else
    if(!SetTimer(NULL,0,40,NULL))return 25;
    MSG msg;
    while(GetMessageW(&msg,NULL,0,0)>0){
        if(msg.message==WM_TIMER){
            if(WaitForSingleObject(game,0)!=WAIT_TIMEOUT)break;
            BOOL show=active();
            if(show!=visible && !display(show))break;
            for(unsigned i=0;i<COUNT;i++)if(keys[i].pending)release(keys+i,!show);
        }else DispatchMessageW(&msg);
    }
    display(FALSE);
    note("closed\r\n");
    return 0;
#endif
}
void entry(void){ExitProcess(run());}

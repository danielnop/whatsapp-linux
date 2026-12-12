/* wintree: dump the window tree of every top-level window and its children.
 * Build: x86_64-w64-mingw32-gcc -O1 -o wintree.exe wintree.c -luser32
 * Run inside the Wine prefix while the app is open. */
#include <windows.h>
#include <stdio.h>

static void dump( HWND hwnd, int depth );

static BOOL CALLBACK child_proc( HWND hwnd, LPARAM lparam )
{
    /* EnumChildWindows walks all descendants; only print direct children here */
    if (GetParent( hwnd ) == (HWND)lparam || GetAncestor( hwnd, GA_PARENT ) == (HWND)lparam)
        dump( hwnd, 1 + (int)GetPropA( (HWND)lparam, "wintree_depth" ) );
    return TRUE;
}

static void dump( HWND hwnd, int depth )
{
    char cls[128] = "", title[128] = "";
    DWORD pid = 0, tid;
    RECT r;
    LONG style, exstyle;

    GetClassNameA( hwnd, cls, sizeof(cls) );
    GetWindowTextA( hwnd, title, sizeof(title) );
    tid = GetWindowThreadProcessId( hwnd, &pid );
    GetWindowRect( hwnd, &r );
    style = GetWindowLongA( hwnd, GWL_STYLE );
    exstyle = GetWindowLongA( hwnd, GWL_EXSTYLE );
    printf( "%*s%p pid=%04lx tid=%04lx vis=%d %ldx%ld@%ld,%ld style=%08lx ex=%08lx cls='%s' title='%s'\n",
            depth * 2, "", hwnd, pid, tid, IsWindowVisible( hwnd ), r.right - r.left, r.bottom - r.top,
            r.left, r.top, style, exstyle, cls, title );
    SetPropA( hwnd, "wintree_depth", (HANDLE)(INT_PTR)depth );
    EnumChildWindows( hwnd, child_proc, (LPARAM)hwnd );
    RemovePropA( hwnd, "wintree_depth" );
}

static BOOL CALLBACK top_proc( HWND hwnd, LPARAM lparam )
{
    char cls[128] = "";
    DWORD pid = 0;

    GetClassNameA( hwnd, cls, sizeof(cls) );
    GetWindowThreadProcessId( hwnd, &pid );
    /* skip the hidden helper/message windows of system processes unless asked */
    if (lparam || IsWindowVisible( hwnd ) || strstr( cls, "WinUI" ) || strstr( cls, "Chrome" ))
        dump( hwnd, 0 );
    return TRUE;
}

int main( int argc, char **argv )
{
    EnumWindows( top_proc, argc > 1 );
    return 0;
}

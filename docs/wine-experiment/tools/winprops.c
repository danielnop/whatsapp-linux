/* winprops: show dcomp capture/cloak properties and the window region of every
 * top-level window of a class.
 * Build: x86_64-w64-mingw32-gcc -O1 -o winprops.exe winprops.c -luser32 -lgdi32
 * Usage: winprops.exe [class]   (default: Chrome_WidgetWin_1) */
#include <windows.h>
#include <stdio.h>
#include <string.h>

static const char *target = "Chrome_WidgetWin_1";

static BOOL CALLBACK proc( HWND hwnd, LPARAM lparam )
{
    char cls[128] = "", title[128] = "";
    HRGN rgn = CreateRectRgn( 0, 0, 0, 0 );
    RECT box = { 0 };
    int type;
    DWORD pid = 0;

    GetClassNameA( hwnd, cls, sizeof(cls) );
    if (strcmp( cls, target )) { DeleteObject( rgn ); return TRUE; }
    GetWindowTextA( hwnd, title, sizeof(title) );
    GetWindowThreadProcessId( hwnd, &pid );
    type = GetWindowRgn( hwnd, rgn );
    GetRgnBox( rgn, &box );
    printf( "%p pid=%04lx vis=%d title='%s' captured=%p cloaked=%p rgnflag=%p rgn_type=%d box=%ld,%ld-%ld,%ld ex=%08lx surf=%p frame=%p size=%p\n",
            hwnd, pid, IsWindowVisible( hwnd ), title,
            GetPropW( hwnd, L"__wine_dcomp_captured_hwnd" ), GetPropW( hwnd, L"__wine_dwm_cloaked" ),
            GetPropW( hwnd, L"__wine_dcomp_captured_rgn" ), type, box.left, box.top, box.right, box.bottom,
            GetWindowLongA( hwnd, GWL_EXSTYLE ),
            GetPropW( hwnd, L"__wine_dcomp_hwnd_surface" ), GetPropW( hwnd, L"__wine_dcomp_hwnd_frame" ),
            GetPropW( hwnd, L"__wine_dcomp_hwnd_size" ) );
    DeleteObject( rgn );
    return TRUE;
}

int main( int argc, char **argv )
{
    if (argc > 1) target = argv[1];
    EnumWindows( proc, 0 );
    return 0;
}

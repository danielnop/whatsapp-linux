/* winalpha: make every top-level window of a class fully opaque (layered alpha 255).
 * Build: x86_64-w64-mingw32-gcc -O1 -o winalpha.exe winalpha.c -luser32
 * Usage: winalpha.exe [class] [alpha]   (default: Chrome_WidgetWin_1 255) */
#include <windows.h>
#include <stdio.h>
#include <stdlib.h>

static const char *target = "Chrome_WidgetWin_1";
static BYTE alpha = 255;

static BOOL CALLBACK proc( HWND hwnd, LPARAM lparam )
{
    char cls[128] = "";
    BYTE cur = 0;
    DWORD flags = 0;
    COLORREF key = 0;

    GetClassNameA( hwnd, cls, sizeof(cls) );
    if (strcmp( cls, target )) return TRUE;
    if (!(GetWindowLongA( hwnd, GWL_EXSTYLE ) & WS_EX_LAYERED)) return TRUE;
    GetLayeredWindowAttributes( hwnd, &key, &cur, &flags );
    printf( "%p alpha=%u flags=%lx -> %u : %d\n", hwnd, cur, flags, alpha,
            SetLayeredWindowAttributes( hwnd, 0, alpha, LWA_ALPHA ) );
    return TRUE;
}

int main( int argc, char **argv )
{
    if (argc > 1) target = argv[1];
    if (argc > 2) alpha = (BYTE)atoi( argv[2] );
    EnumWindows( proc, 0 );
    return 0;
}

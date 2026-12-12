/* winrestore: restore and bring to front every top-level window of a class.
 * Build: x86_64-w64-mingw32-gcc -O1 -o winrestore.exe winrestore.c -luser32
 * Usage: winrestore.exe [class]   (default: WinUIDesktopWin32WindowClass) */
#include <windows.h>
#include <stdio.h>

static const char *target = "WinUIDesktopWin32WindowClass";

static BOOL CALLBACK proc( HWND hwnd, LPARAM lparam )
{
    char cls[128] = "";

    GetClassNameA( hwnd, cls, sizeof(cls) );
    if (strcmp( cls, target )) return TRUE;
    printf( "%p iconic=%d -> restore\n", hwnd, IsIconic( hwnd ) );
    ShowWindow( hwnd, SW_RESTORE );
    SetForegroundWindow( hwnd );
    return TRUE;
}

int main( int argc, char **argv )
{
    if (argc > 1) target = argv[1];
    EnumWindows( proc, 0 );
    return 0;
}

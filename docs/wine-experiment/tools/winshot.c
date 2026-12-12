/* winshot: capture a top-level window as Wine sees it (BitBlt from the screen
 * DC over the window rect, plus PrintWindow) and save both as 24-bit BMPs.
 * Build: x86_64-w64-mingw32-gcc -O1 -o winshot.exe winshot.c -lgdi32 -luser32
 * Usage: winshot.exe <out-prefix> [class]  (default: WinUIDesktopWin32WindowClass)
 * Writes <out-prefix>-screen.bmp and <out-prefix>-print.bmp. */
#include <windows.h>
#include <stdio.h>

static BOOL save_bmp( const char *path, HDC mem, HBITMAP bmp, int w, int h )
{
    BITMAPINFOHEADER bi = { sizeof(bi), w, h, 1, 24, BI_RGB };
    BITMAPFILEHEADER bf = { 0x4d42 };
    int stride = ((w * 3 + 3) & ~3);
    DWORD size = stride * h;
    BYTE *bits = malloc( size );
    FILE *f;

    if (!bits) return FALSE;
    GetDIBits( mem, bmp, 0, h, bits, (BITMAPINFO *)&bi, DIB_RGB_COLORS );
    bf.bfOffBits = sizeof(bf) + sizeof(bi);
    bf.bfSize = bf.bfOffBits + size;
    if (!(f = fopen( path, "wb" ))) { free( bits ); return FALSE; }
    fwrite( &bf, sizeof(bf), 1, f );
    fwrite( &bi, sizeof(bi), 1, f );
    fwrite( bits, size, 1, f );
    fclose( f );
    free( bits );
    return TRUE;
}

int main( int argc, char **argv )
{
    const char *cls = argc > 2 ? argv[2] : "WinUIDesktopWin32WindowClass";
    char path[MAX_PATH];
    HWND hwnd;
    RECT rc;
    HDC screen, mem;
    HBITMAP bmp;
    int w, h;

    if (argc < 2) { fprintf( stderr, "usage: winshot.exe <out-prefix> [class]\n" ); return 1; }
    if (!(hwnd = FindWindowA( cls, NULL ))) { fprintf( stderr, "window %s not found\n", cls ); return 1; }
    GetWindowRect( hwnd, &rc );
    w = rc.right - rc.left;
    h = rc.bottom - rc.top;
    printf( "%p %dx%d@%ld,%ld iconic=%d\n", hwnd, w, h, rc.left, rc.top, IsIconic( hwnd ) );
    if (w <= 0 || h <= 0) return 1;

    screen = GetDC( NULL );
    mem = CreateCompatibleDC( screen );
    bmp = CreateCompatibleBitmap( screen, w, h );
    SelectObject( mem, bmp );

    BitBlt( mem, 0, 0, w, h, screen, rc.left, rc.top, SRCCOPY );
    snprintf( path, sizeof(path), "%s-screen.bmp", argv[1] );
    printf( "screen: %s\n", save_bmp( path, mem, bmp, w, h ) ? path : "failed" );

    PatBlt( mem, 0, 0, w, h, WHITENESS );
    PrintWindow( hwnd, mem, 0 );
    snprintf( path, sizeof(path), "%s-print.bmp", argv[1] );
    printf( "print: %s\n", save_bmp( path, mem, bmp, w, h ) ? path : "failed" );

    DeleteObject( bmp );
    DeleteDC( mem );
    ReleaseDC( NULL, screen );
    return 0;
}

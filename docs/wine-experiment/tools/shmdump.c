/* shmdump: print the header of a Wine dcomp SHM frame (Local\wine_dcomp_shm_%08x)
 * and, when it carries CPU pixels (hdr[4] == 0), save them as a BMP.
 * Build: x86_64-w64-mingw32-gcc -O1 -o shmdump.exe shmdump.c
 * Usage: shmdump.exe <kmt-handle-hex> [out.bmp] */
#include <windows.h>
#include <stdio.h>
#include <stdlib.h>

int main( int argc, char **argv )
{
    char name[64];
    HANDLE map;
    UINT *hdr;
    unsigned int key;

    if (argc < 2) { fprintf( stderr, "usage: shmdump <handle> [out.bmp]\n" ); return 1; }
    key = strtoul( argv[1], NULL, 16 );
    sprintf( name, "Local\\wine_dcomp_shm_%08x", key );
    if (!(map = OpenFileMappingA( FILE_MAP_READ, FALSE, name )))
    {
        printf( "%s: not found (%lu)\n", name, GetLastError() );
        return 1;
    }
    if (!(hdr = MapViewOfFile( map, FILE_MAP_READ, 0, 0, 0 ))) { printf( "map failed\n" ); return 1; }
    printf( "%s: w=%u h=%u pitch=%u seq=%u magic=%08x pid=%04x nt=%08x size=%u gen=%u\n", name,
            hdr[0], hdr[1], hdr[2], hdr[3], hdr[4], hdr[5], hdr[6], hdr[7], hdr[8] );

    if (argc > 2 && !hdr[4] && hdr[0] && hdr[1] && hdr[0] <= 4096 && hdr[1] <= 2160)
    {
        BITMAPFILEHEADER fh = { 0 };
        BITMAPINFOHEADER ih = { sizeof(ih) };
        const BYTE *px = (const BYTE *)hdr + 64;
        UINT y, nonzero = 0;
        FILE *f = fopen( argv[2], "wb" );

        ih.biWidth = hdr[0];
        ih.biHeight = -(LONG)hdr[1];
        ih.biPlanes = 1;
        ih.biBitCount = 32;
        fh.bfType = 0x4d42;
        fh.bfOffBits = sizeof(fh) + sizeof(ih);
        fh.bfSize = fh.bfOffBits + hdr[0] * 4 * hdr[1];
        fwrite( &fh, sizeof(fh), 1, f );
        fwrite( &ih, sizeof(ih), 1, f );
        for (y = 0; y < hdr[1]; y++)
        {
            UINT x;
            fwrite( px + (SIZE_T)y * hdr[2], hdr[0] * 4, 1, f );
            for (x = 0; x < hdr[0] * 4; x += 64) nonzero += px[(SIZE_T)y * hdr[2] + x] != 0;
        }
        fclose( f );
        printf( "saved %s, nonzero samples %u\n", argv[2], nonzero );
    }
    return 0;
}

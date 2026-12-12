#!/usr/bin/env python3
"""Grab only a rectangle of the X screen (root window) and save it as PNG.
usage: xgrab.py <out.png> <x> <y> <width> <height>"""
import ctypes, ctypes.util, struct, sys, zlib

x = ctypes.CDLL(ctypes.util.find_library('X11'))
x.XOpenDisplay.restype = ctypes.c_void_p
x.XDefaultRootWindow.restype = ctypes.c_ulong
x.XDefaultRootWindow.argtypes = [ctypes.c_void_p]


class XImage(ctypes.Structure):
    _fields_ = [('width', ctypes.c_int), ('height', ctypes.c_int), ('xoffset', ctypes.c_int),
                ('format', ctypes.c_int), ('data', ctypes.POINTER(ctypes.c_ubyte)),
                ('byte_order', ctypes.c_int), ('bitmap_unit', ctypes.c_int), ('bitmap_bit_order', ctypes.c_int),
                ('bitmap_pad', ctypes.c_int), ('depth', ctypes.c_int), ('bytes_per_line', ctypes.c_int),
                ('bits_per_pixel', ctypes.c_int)]


x.XGetImage.restype = ctypes.POINTER(XImage)
x.XGetImage.argtypes = [ctypes.c_void_p, ctypes.c_ulong, ctypes.c_int, ctypes.c_int, ctypes.c_uint, ctypes.c_uint,
                        ctypes.c_ulong, ctypes.c_int]


def png(path, w, h, rows):
    def chunk(t, d):
        return struct.pack('>I', len(d)) + t + d + struct.pack('>I', zlib.crc32(t + d) & 0xffffffff)
    raw = b''.join(b'\0' + r for r in rows)
    open(path, 'wb').write(b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 2, 0, 0, 0))
                           + chunk(b'IDAT', zlib.compress(raw, 6)) + chunk(b'IEND', b''))


def main():
    out, px, py, w, h = sys.argv[1], *map(int, sys.argv[2:6])
    dpy = x.XOpenDisplay(None)
    img = x.XGetImage(dpy, x.XDefaultRootWindow(dpy), px, py, w, h, 0xffffffff, 2)  # ZPixmap
    im = img.contents
    bpl, bpp = im.bytes_per_line, im.bits_per_pixel // 8
    buf = ctypes.string_at(im.data, bpl * h)
    rows = []
    for yy in range(h):
        line = buf[yy * bpl: yy * bpl + w * bpp]
        rows.append(b''.join(bytes((line[i + 2], line[i + 1], line[i])) for i in range(0, len(line), bpp)))
    png(out, w, h, rows)
    print('guardado', out, f'{w}x{h}')


if __name__ == '__main__':
    main()

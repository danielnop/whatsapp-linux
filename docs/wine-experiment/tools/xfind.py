#!/usr/bin/env python3
"""List X11 windows (whole tree, including unmanaged/override-redirect ones)
whose WM_NAME matches a substring, with geometry and map state.
usage: xfind.py <substring>"""
import ctypes, ctypes.util, sys

x = ctypes.CDLL(ctypes.util.find_library('X11'))
x.XOpenDisplay.restype = ctypes.c_void_p
x.XDefaultRootWindow.restype = ctypes.c_ulong
x.XDefaultRootWindow.argtypes = [ctypes.c_void_p]
x.XQueryTree.argtypes = [ctypes.c_void_p, ctypes.c_ulong, ctypes.POINTER(ctypes.c_ulong), ctypes.POINTER(ctypes.c_ulong),
                         ctypes.POINTER(ctypes.POINTER(ctypes.c_ulong)), ctypes.POINTER(ctypes.c_uint)]
x.XFetchName.argtypes = [ctypes.c_void_p, ctypes.c_ulong, ctypes.POINTER(ctypes.c_char_p)]
x.XFree.argtypes = [ctypes.c_void_p]


class XWindowAttributes(ctypes.Structure):
    _fields_ = [('x', ctypes.c_int), ('y', ctypes.c_int), ('width', ctypes.c_int), ('height', ctypes.c_int),
                ('border_width', ctypes.c_int), ('depth', ctypes.c_int), ('visual', ctypes.c_void_p),
                ('root', ctypes.c_ulong), ('class_', ctypes.c_int), ('bit_gravity', ctypes.c_int),
                ('win_gravity', ctypes.c_int), ('backing_store', ctypes.c_int), ('backing_planes', ctypes.c_ulong),
                ('backing_pixel', ctypes.c_ulong), ('save_under', ctypes.c_int), ('colormap', ctypes.c_ulong),
                ('map_installed', ctypes.c_int), ('map_state', ctypes.c_int), ('all_event_masks', ctypes.c_long),
                ('your_event_mask', ctypes.c_long), ('do_not_propagate_mask', ctypes.c_long),
                ('override_redirect', ctypes.c_int), ('screen', ctypes.c_void_p)]


x.XGetWindowAttributes.argtypes = [ctypes.c_void_p, ctypes.c_ulong, ctypes.POINTER(XWindowAttributes)]


def walk(dpy, win, depth, needle, out):
    name = ctypes.c_char_p()
    if x.XFetchName(dpy, win, ctypes.byref(name)) and name.value:
        n = name.value.decode('utf-8', 'replace')
        x.XFree(name)
    else:
        n = ''
    if needle.lower() in n.lower():
        a = XWindowAttributes()
        x.XGetWindowAttributes(dpy, win, ctypes.byref(a))
        out.append((win, n, a.width, a.height, a.x, a.y, a.map_state, a.override_redirect, depth))
    root, parent = ctypes.c_ulong(), ctypes.c_ulong()
    children, nchild = ctypes.POINTER(ctypes.c_ulong)(), ctypes.c_uint()
    if x.XQueryTree(dpy, win, ctypes.byref(root), ctypes.byref(parent), ctypes.byref(children), ctypes.byref(nchild)):
        kids = [children[i] for i in range(nchild.value)]
        if nchild.value:
            x.XFree(children)
        for k in kids:
            walk(dpy, k, depth + 1, needle, out)


def main():
    dpy = x.XOpenDisplay(None)
    out = []
    walk(dpy, x.XDefaultRootWindow(dpy), 0, sys.argv[1], out)
    for w, n, wd, ht, px, py, ms, ovr, d in out:
        print(f'0x{w:x} name={n!r} {wd}x{ht}@{px},{py} mapped={ms == 2} override_redirect={bool(ovr)} depth={d}')


if __name__ == '__main__':
    main()

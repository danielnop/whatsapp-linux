/* d3dred: minimal D3D11 swapchain that clears its window to red for N seconds.
 * Tells apart "wined3d cannot present to an X window here" from "dcomp
 * presents a black frame".
 * Build: x86_64-w64-mingw32-gcc -O1 -o d3dred.exe d3dred.c -ld3d11 -ldxgi -luser32
 * Usage: d3dred.exe [seconds] [flip]   (flip: use FLIP_SEQUENTIAL like dcomp) */
#define COBJMACROS
#define INITGUID
#include <windows.h>
#include <d3d11.h>
#include <dxgi1_2.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

int main( int argc, char **argv )
{
    int seconds = argc > 1 ? atoi( argv[1] ) : 10;
    BOOL flip = argc > 2 && !strcmp( argv[2], "flip" );
    WNDCLASSA wc = { 0 };
    DXGI_SWAP_CHAIN_DESC1 desc = { 0 };
    ID3D11Device *device;
    ID3D11DeviceContext *ctx;
    IDXGIFactory2 *factory;
    IDXGISwapChain1 *swapchain;
    ID3D11Texture2D *back;
    ID3D11RenderTargetView *rtv;
    const float red[4] = { 1.0f, 0.0f, 0.0f, 1.0f };
    DWORD end;
    HWND hwnd;
    HRESULT hr;
    MSG msg;

    wc.lpfnWndProc = DefWindowProcA;
    wc.hInstance = GetModuleHandleA( NULL );
    wc.lpszClassName = "d3dred";
    RegisterClassA( &wc );
    hwnd = CreateWindowA( "d3dred", "d3dred", WS_OVERLAPPEDWINDOW | WS_VISIBLE,
                          100, 100, 400, 300, NULL, NULL, wc.hInstance, NULL );

    hr = D3D11CreateDevice( NULL, D3D_DRIVER_TYPE_HARDWARE, NULL, D3D11_CREATE_DEVICE_BGRA_SUPPORT,
                            NULL, 0, D3D11_SDK_VERSION, &device, NULL, &ctx );
    if (FAILED(hr)) { printf( "D3D11CreateDevice %#lx\n", hr ); return 1; }
    CreateDXGIFactory1( &IID_IDXGIFactory2, (void **)&factory );
    desc.Width = 400;
    desc.Height = 300;
    desc.Format = DXGI_FORMAT_B8G8R8A8_UNORM;
    desc.SampleDesc.Count = 1;
    desc.BufferCount = 2;
    desc.BufferUsage = DXGI_USAGE_RENDER_TARGET_OUTPUT;
    desc.SwapEffect = flip ? DXGI_SWAP_EFFECT_FLIP_SEQUENTIAL : DXGI_SWAP_EFFECT_DISCARD;
    hr = IDXGIFactory2_CreateSwapChainForHwnd( factory, (IUnknown *)device, hwnd, &desc, NULL, NULL, &swapchain );
    if (FAILED(hr)) { printf( "CreateSwapChainForHwnd %#lx\n", hr ); return 1; }
    IDXGISwapChain1_GetBuffer( swapchain, 0, &IID_ID3D11Texture2D, (void **)&back );
    ID3D11Device_CreateRenderTargetView( device, (ID3D11Resource *)back, NULL, &rtv );
    printf( "presenting red, flip=%d, %d s\n", flip, seconds );
    fflush( stdout );

    end = GetTickCount() + seconds * 1000;
    while (GetTickCount() < end)
    {
        while (PeekMessageA( &msg, NULL, 0, 0, PM_REMOVE )) DispatchMessageA( &msg );
        ID3D11DeviceContext_OMSetRenderTargets( ctx, 1, &rtv, NULL );
        ID3D11DeviceContext_ClearRenderTargetView( ctx, rtv, red );
        IDXGISwapChain1_Present( swapchain, 1, 0 );
        if (flip)
        {
            /* flip model: rebind the current back buffer */
            ID3D11RenderTargetView_Release( rtv );
            ID3D11Texture2D_Release( back );
            IDXGISwapChain1_GetBuffer( swapchain, 0, &IID_ID3D11Texture2D, (void **)&back );
            ID3D11Device_CreateRenderTargetView( device, (ID3D11Resource *)back, NULL, &rtv );
        }
        Sleep( 16 );
    }
    return 0;
}

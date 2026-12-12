#!/usr/bin/env python3
"""Resolve official Microsoft Store package URLs via the FE3 (Windows Update) service.
Port of dlls/windows.applicationmodel/store_fe3.c from wine-ultimate.
usage: fe3_fetch.py <WuCategoryId> <outdir> [--download REGEX]"""
import re, sys, os, html, urllib.request, uuid

FE3 = "https://fe3.delivery.mp.microsoft.com/ClientWebService/client.asmx"
NS = ('xmlns:a="http://www.w3.org/2005/08/addressing" xmlns:s="http://www.w3.org/2003/05/soap-envelope"')
SEC = ('<o:Security s:mustUnderstand="1" xmlns:o="http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-wssecurity-secext-1.0.xsd">'
       '<wuws:WindowsUpdateTicketsToken wsu:id="ClientMSA" xmlns:wsu="http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-wssecurity-utility-1.0.xsd" '
       'xmlns:wuws="http://schemas.microsoft.com/msus/2014/10/WindowsUpdateAuthorization">'
       '<TicketType Name="MSA" Version="1.0" Policy="MBI_SSL"/></wuws:WindowsUpdateTicketsToken></o:Security>')
CWS = "http://www.microsoft.com/SoftwareDistribution/Server/ClientWebService"
NONLEAF = [1,2,3,11,19,2359974,5169044,8788830,23110993,23110994,59830006,59830007,59830008,60484010,
           62450018,62450019,62450020,98959022,98959023,98959024,98959025,98959026,129905029,130040030,
           130040031,130040032,130040033,138372035,138372036,139536037,158941041,158941042,158941043,158941044]
DEVATTR = ("E:BranchReadinessLevel=CBB&amp;CurrentBranch=19041&amp;FlightRing=Retail&amp;AttrDataVer=57&amp;"
           "InstallLanguage=en-US&amp;OSUILocale=en-US&amp;InstallationType=Client&amp;OSSkuId=48&amp;"
           "ProcessorManufacturer=GenuineIntel&amp;AppVer=10.0.19041.1&amp;OSArchitecture=AMD64&amp;"
           "IsDeviceRetailDemo=0&amp;IsFlightingEnabled=0&amp;TelemetryLevel=1&amp;WuClientVer=10.0.19041.1&amp;"
           "OSVersion=10.0.26100.1&amp;DeviceFamily=Windows.Desktop")


def env(action, to, body):
    return (f'<s:Envelope {NS}><s:Header><a:Action s:mustUnderstand="1">{CWS}/{action}</a:Action>'
            f'<a:MessageID>urn:uuid:{uuid.uuid4()}</a:MessageID><a:To s:mustUnderstand="1">{to}</a:To>'
            f'{SEC}</s:Header><s:Body>{body}</s:Body></s:Envelope>')


import ssl
CTX = ssl.create_default_context()
# FE3 chains to "Microsoft Root Certificate Authority 2011", absent from Linux CA bundles.
CTX.load_verify_locations(os.path.join(os.path.dirname(os.path.abspath(__file__)), "msroot2011.pem"))


def post(url, xml):
    req = urllib.request.Request(url, xml.encode(), {"Content-Type": "application/soap+xml; charset=utf-8"})
    with urllib.request.urlopen(req, timeout=90, context=CTX) as r:
        return r.read().decode("utf-8", "replace")


def main():
    cat, outdir = sys.argv[1], sys.argv[2]
    dl_re = re.compile(sys.argv[4]) if len(sys.argv) > 4 and sys.argv[3] == "--download" else None
    os.makedirs(outdir, exist_ok=True)

    r = post(FE3, env("GetCookie", FE3, f'<GetCookie xmlns="{CWS}"/>'))
    enc = re.search(r"<EncryptedData>(.*?)</EncryptedData>", r).group(1)
    exp = re.search(r"<Expiration>(.*?)</Expiration>", r).group(1)

    ids = "".join(f"<int>{i}</int>" for i in NONLEAF)
    body = (f'<SyncUpdates xmlns="{CWS}"><cookie><Expiration>{exp}</Expiration><EncryptedData>{enc}</EncryptedData></cookie>'
            f'<parameters><ExpressQuery>false</ExpressQuery><InstalledNonLeafUpdateIDs>{ids}</InstalledNonLeafUpdateIDs>'
            '<OtherCachedUpdateIDs/><SkipSoftwareSync>false</SkipSoftwareSync><NeedTwoGroupOutOfScopeUpdates>true</NeedTwoGroupOutOfScopeUpdates>'
            f'<FilterAppCategoryIds><CategoryIdentifier><Id>{cat}</Id></CategoryIdentifier></FilterAppCategoryIds>'
            '<TreatAppCategoryIdsAsInstalled>true</TreatAppCategoryIdsAsInstalled><AlsoPerformRegularSync>false</AlsoPerformRegularSync>'
            '<ComputerSpec/><ExtendedUpdateInfoParameters><XmlUpdateFragmentTypes><XmlUpdateFragmentType>Extended</XmlUpdateFragmentType>'
            '</XmlUpdateFragmentTypes><Locales><string>en-US</string></Locales></ExtendedUpdateInfoParameters>'
            '<ClientPreferredLanguages><string>en-US</string></ClientPreferredLanguages>'
            f'<ProductsParameters><SyncCurrentVersionOnly>false</SyncCurrentVersionOnly><DeviceAttributes>{DEVATTR}</DeviceAttributes>'
            '<CallerAttributes>E:Interactive=1&amp;IsSeeker=1&amp;Acquisition=1&amp;SheddingAware=1&amp;'
            'Id=Acquisition%3BMicrosoft.WindowsStore_8wekyb3d8bbwe&amp;</CallerAttributes><Products/></ProductsParameters>'
            '</parameters></SyncUpdates>')
    r = html.unescape(post(FE3, env("SyncUpdates", FE3, body)))
    open(os.path.join(outdir, "sync.xml"), "w").write(r)

    # numeric ID -> file name (from ExtendedUpdateInfo); numeric ID -> (UpdateID, rev) for SecuredFragment entries
    names = {}
    for m in re.finditer(r"<Update><ID>(\d+)</ID><Xml>(.*?)</Xml></Update>", r, re.S):
        f = re.search(r'<File FileName="([^"]+)"[^>]*?Size="(\d+)"', m.group(2))
        pm = re.search(r'PackageMoniker="([^"]+)"', m.group(2))
        if f:
            names[m.group(1)] = (f.group(1), int(f.group(2)), pm.group(1) if pm else "")
    pkgs = []
    for m in re.finditer(r"<UpdateInfo><ID>(\d+)</ID>.*?</UpdateInfo>", r, re.S):
        blk = m.group(0)
        if "SecuredFragment" not in blk:
            continue
        uid = re.search(r'UpdateID="([^"]+)"', blk).group(1)
        rev = re.search(r'RevisionNumber="([^"]+)"', blk).group(1)
        fn, size, moniker = names.get(m.group(1), ("?", 0, ""))
        pm = re.search(r'PackageMoniker="([^"]+)"', blk)
        moniker = pm.group(1) if pm else moniker
        pkgs.append((moniker or fn, fn, size, uid, rev))

    for moniker, fn, size, uid, rev in sorted(pkgs):
        mark = "*" if dl_re and dl_re.search(moniker) else " "
        print(f"{mark} {moniker:90s} {size/1048576:8.1f} MB  {fn}")
        if mark != "*":
            continue
        b2 = (f'<GetExtendedUpdateInfo2 xmlns="{CWS}"><updateIDs><UpdateIdentity><UpdateID>{uid}</UpdateID>'
              f'<RevisionNumber>{rev}</RevisionNumber></UpdateIdentity></updateIDs><infoTypes><XmlUpdateFragmentType>FileUrl'
              f'</XmlUpdateFragmentType></infoTypes><deviceAttributes>{DEVATTR}</deviceAttributes></GetExtendedUpdateInfo2>')
        rr = post(FE3 + "/secured", env("GetExtendedUpdateInfo2", FE3 + "/secured", b2))
        urls = [html.unescape(u) for u in re.findall(r"<Url>(.*?)</Url>", rr)]
        url = next((u for u in urls if "tlu.dl.delivery.mp.microsoft.com" in u), urls[0] if urls else None)
        if not url:
            print("   !! no URL"); continue
        ext = os.path.splitext(fn)[1] or ".msix"
        dest = os.path.join(outdir, moniker + ext)
        print(f"   -> {dest}")
        urllib.request.urlretrieve(url, dest)


if __name__ == "__main__":
    main()

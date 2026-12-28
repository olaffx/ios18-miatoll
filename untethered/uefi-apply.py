#!/usr/bin/env python3
"""uefi-apply.py MU_SILICIUM_DIR: make Mu-Silicium v3.6 (miatoll) start the XNU loader.

  BootShim   copies the "XNUP" payload behind the UEFI image to 0xB0000000
  BDS        with nothing else to boot, starts loader.efi from that payload (writes nothing to storage)
  memory map reserves the payload's 64 MB

Derived from HakiOS's UEFI changes. SPDX-License-Identifier: BSD-2-Clause-Patent
"""
import os
import sys

os.chdir(sys.argv[1])


def sub(path, old, new):
    s = open(path, newline='').read()
    nl = '\r\n' if '\r\n' in s else '\n'
    old, new = old.replace('\n', nl), new.replace('\n', nl)
    if s.count(old) != 1:
        sys.exit(f'uefi-apply.py: {path}: expected exactly one {old!r} (already applied, or not v3.6?)')
    open(path, 'w', newline='').write(s.replace(old, new))


L = 'Silicon/Silicium/SiliciumPkg/Library/PlatformBootManagerLib/'
sub('BootShim/BootShim.S', '  ldr   x5, =FD_BASE\n\n_Entry:', '''#ifdef PAYLOAD_BASE
  /* x4 points just past the FD: an optional "XNUP" payload may follow */
  ldr   w2, [x4]
  movz  w3, #0x4E58
  movk  w3, #0x5055, lsl #16
  cmp   w2, w3
  b.ne  _NoPayload
  ldr   w6, [x4, #4]    /* Payload Size */
  add   x6, x6, #23     /* Header + Round Up to 16 */
  and   x6, x6, #~15
  movz  x5, #(PAYLOAD_BASE >> 16), lsl #16
_PayloadLoop:
  ldp   x2, x3, [x4], #16
  stp   x2, x3, [x5], #16
  subs  x6, x6, #16
  b.ne  _PayloadLoop
_NoPayload:
#endif
  ldr   x5, =FD_BASE

_Entry:''')
sub('BootShim/Makefile', '-DFD_SIZE=$(FD_SIZE)', '-DFD_SIZE=$(FD_SIZE) -DPAYLOAD_BASE=0xB0000000')
sub(L + 'PlatformBootManager.c', '#include "PlatformBootManager.h"',
    '#include "PlatformBootManager.h"\n\nVOID XnuLoaderMain (VOID);')
sub(L + 'PlatformBootManager.c', '  // Display No Boot OS Logo\n',
    '  // Start the XNU loader from the payload (returns only if there is none)\n  XnuLoaderMain ();\n\n'
    '  // Display No Boot OS Logo\n')
sub(L + 'PlatformBootManagerLib.inf', '  KeyCallback.c', '  KeyCallback.c\n  XnuLoader.c')
sub(L + 'PlatformBootManagerLib.inf', '  PrintLib\n', '  PrintLib\n  BaseLib\n')
with open(L + 'XnuLoader.c', 'w') as f:
    f.write('''/** Starts loader.efi from the "XNUP" payload the boot shim copied to RAM.
  Reduced from HakiOS's XnuLoader.c. SPDX-License-Identifier: BSD-2-Clause-Patent **/
#include <Uefi.h>
#include <Library/BaseLib.h>
#include <Library/UefiBootServicesTableLib.h>

#define XNU_PAYLOAD_BASE      0xB0000000ULL
#define XNU_PAYLOAD_MAX_SIZE  0x04000000ULL
#define XNU_PAYLOAD_MAGIC     0x50554E58 // "XNUP"

typedef struct { UINT32 Magic; UINT32 Size; } XNU_PAYLOAD_HEADER;
typedef struct { CHAR8 Name[16]; UINT32 Size; UINT32 Reserved; } XNU_PAYLOAD_ENTRY;

VOID
XnuLoaderMain (VOID)
{
  XNU_PAYLOAD_HEADER *Header = (XNU_PAYLOAD_HEADER *)XNU_PAYLOAD_BASE;
  UINT8              *Cursor;
  UINT8              *End;

  if (Header->Magic != XNU_PAYLOAD_MAGIC || Header->Size > XNU_PAYLOAD_MAX_SIZE) {
    return;
  }

  Cursor = (UINT8 *)(Header + 1);
  End    = Cursor + Header->Size;
  while (Cursor + sizeof (XNU_PAYLOAD_ENTRY) <= End) {
    XNU_PAYLOAD_ENTRY *Entry = (XNU_PAYLOAD_ENTRY *)Cursor;

    if (Entry->Name[0] == 0) {
      break;
    }
    if (AsciiStrnCmp (Entry->Name, "loader.efi", sizeof (Entry->Name)) == 0) {
      EFI_HANDLE Handle;

      if (!EFI_ERROR (gBS->LoadImage (FALSE, gImageHandle, NULL, Entry + 1, Entry->Size, &Handle))) {
        gBS->StartImage (Handle, NULL, NULL);
      }
      return;
    }
    Cursor += sizeof (XNU_PAYLOAD_ENTRY) + ALIGN_VALUE (Entry->Size, 16);
  }
}
''')
sub('Platforms/Xiaomi/miatollPkg/Library/MemoryMapLib/MemoryMapLib.c', '  // Other Memory Regions',
    '  {"XNU Payload",       0xB0000000, 0x04000000, AddMem, SYS_MEM, SYS_MEM_CAP, Reserv, WRITE_BACK_XN},\n\n'
    '  // Other Memory Regions')
print('uefi-apply.py: done')

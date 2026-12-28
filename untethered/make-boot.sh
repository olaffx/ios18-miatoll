#!/bin/bash
# make-boot.sh OUT.img: one boot image that starts iOS by itself (UEFI + loader + kernel + small image + identity).
# Built first (Documentation/joyeuse-ipados18.md): kernel, loader, UEFI in firmware/miatoll/uefi/, root26-darwin.sh.
#   IOS            unpacked IPSW with root26-darwin.apfs and flashboot.apfs
#   DARWIN_DEVICES your board files outside git, with storage { } for your own darwin partition
#   IDENTITY_BLOB  optional: mkidentity.py --blob output (for the iPhone layout)
set -euo pipefail
: "${IOS:?}" "${DARWIN_DEVICES:?}"
OUT=$(realpath -m "${1:?usage: make-boot.sh OUT.img}")
cd "$(dirname "$0")/.."
KERNEL=${KERNEL:-../xnu-12377-darwin/BUILD/obj/mach.development.bcm2837}
ARGS="loader_return_after=0 cpufreq=1 buttons=1 gpu=0 wifi=1 adsp=1 haptic=0 touchscreen=0 launchd_unsecure_cache=1
 ufs=2 root_apfs=ufs_darwin ufs_write=1 var_apfs=1 a618=8 a618_level=6 metal=1 gl=0 ft8756=1 backlight=2 qg=1 charge=1
 aw8624=5 torch=3 adsp_after=15 sound=4 modem=1 modem_after=15 if_attach_nx=3 bt=2 island=0 ipc_opted_out=1 cpus=8
 bootcpu=7 poster_collections=1"
payload=$(mktemp)
trap 'rm -f "$payload"' EXIT
python3 arch/arm64/boot/mkpayload.py -o "$payload" loader.efi=arch/arm64/boot/loader.efi kernel="$KERNEL" \
	ramdisk="$IOS/root26-darwin.apfs" resident="$IOS/flashboot.apfs" \
	${IDENTITY_BLOB:+identity="$IDENTITY_BLOB"} --cmdline "$(echo $ARGS) ${EXTRA_ARGS:-}"
python3 arch/arm64/boot/mkboot.py --board miatoll -p "$payload" -o "$OUT"

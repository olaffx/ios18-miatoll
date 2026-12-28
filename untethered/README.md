# Untethered iPadOS 18 with the iPhone layout on `joyeuse`

Additions to [the port guide](../Documentation/joyeuse-ipados18.md): an iPhone-shaped screen, one large `darwin`
partition with the data volume on flash, and a boot image that needs no computer.

## Status

| What | State |
| --- | --- |
| iPhone XR layout (`828x1792`) | Works: normal proportions, 60 fps |
| 112.7 GiB `darwin`, data on flash (`var_apfs=1`) | Works: settings stay after a restart |
| Image flashed to the `boot` partition (power button) | Works |
| Sileo and ElleKit in the system image | Built and flashed |
| Keeping Sileo packages, repos and tweaks over a restart | **Simulated on a PC only, not yet confirmed on the phone** |
| Camera | Missing: the board has no camera description and the driver is for another chip |
| Wi-Fi, sound, Bluetooth | Not checked |

## Warning

This edits the partition table and, in the large layout, **erases Android**. A wrong number can leave the phone unable
to start. Back up the partition table, `persist`, `modemst1`, `modemst2`, `fsg`, `fsc`, `boot` and `dtbo` first, and
keep those backups private. Never touch `persist`, `modem*`, `fsg`, `fsc`, `abl`, `xbl` or `recovery`.

## 1. Build the UEFI

```sh
git clone -b v3.6 https://github.com/Project-Silicium/Mu-Silicium
python3 untethered/uefi-apply.py Mu-Silicium
cd Mu-Silicium && git submodule update --init --recursive
python3 -m venv ../venv && . ../venv/bin/activate && pip install -r pip-requirements.txt
python3 build_uefi.py -d miatoll -r RELEASE        # with LLVM 18.1.8
```

Copy `Build/miatollPkg/RELEASE_CLANGPDB/FV/MIATOLL_UEFI.fd` to `firmware/miatoll/uefi/SILICIUM_UEFI.fd`,
`BootShim/BootShim.bin` beside it, and `Resources/DTBs/miatoll.dtb` as `device-tree.dtb`. Without `mono`, the x86
assembler download fails; an ARM build does not need it: move `Mu_Basecore/BaseTools/Bin/nasm_ext_dep.yaml` away.

## 2. The iPhone layout

Unpack `iPhone11,8_18.7.12_22H390` with `darwin/tools/unpack.sh`, then:

```sh
python3 arch/arm64/boot/mkidentity.py --arm64 --no-watch --no-gps --blob n841-arm64.idnt $XR/DeviceTree.bin
mkdir overlay; (cd $XR/rootfs && S=System/Library && cp -a --parents \
  $S/EventTimingProfiles/N841.*.plist Library/Audio/Tunings/N841 $S/PrivateFrameworks/MediaExperience.framework/N841 \
  $S/PrivateFrameworks/TextInputUI.framework/KBLayouts_iPhone.dat $S/CoreServices/SpringBoard.app/DefaultIconState*~iphone.plist \
  Library/Wallpaper/DefaultWallpapers~iphone.plist Library/Wallpaper/Collections/*~iphone* "$OLDPWD/overlay/")
OVERLAY=$PWD/overlay LOCTABLE_IPHONE=1 WALLPAPER=stock LAUNCHDAEMONS=$IOS/jobs26 MODEM_FW=$MODEM_FW \
  python3 darwin/tools/mkimage26.py --metal $IOS/system18-iphone.apfs
```

## 3. One large partition (erases Android)

In your own `board.dts` (outside git) set `storage { }` to the new partition, `write-first = <2097152>`, then rebuild
the kernel and loader. The data volume starts at block 3145728 of `darwin` and takes the rest. It needs `apfsprogs`:
run `root26-darwin.sh` with `MKAPFS=/usr/sbin/mkapfs`.

Read your own numbers with `sgdisk --print /dev/block/sda` in recovery. On the tested 128 GB phone, `super` (17),
`userdata` (18) and the old `darwin` (19) were contiguous and became one `darwin` from the start of `super` to the end
of `userdata`. Delete them and create it with `sgdisk --delete ... --new ... --change-name ... --partition-guid ...`,
check that every other entry is unchanged, then:

```sh
fastboot -S 512M flash darwin $IOS/system18-iphone.apfs
```

If fastboot stops answering after a flash, run `fastboot reboot bootloader` or hold Power + Volume Down.

## 4. Boot

```sh
IOS=... DARWIN_DEVICES=... IDENTITY_BLOB=n841-arm64.idnt untethered/make-boot.sh boot-ios.img
fastboot boot boot-ios.img          # test from RAM first
fastboot flash boot boot-ios.img    # permanent; put your boot backup back to undo
```

Use `EXTRA_ARGS=var_apfs=format` once if you want an empty data volume; do not leave it in a flashed image.

If the first start with `var_apfs=1` stays on the boot text, start once from RAM with
`EXTRA_ARGS=var_apfs=format` (this empties the data volume), then use the normal image.

## Sileo

Run `components/tweaks/tools/mk-jb.sh` before `mkimage26.py`; it downloads the Procursus bootstrap, Sileo and ElleKit,
and the image then includes them. `/var/jb` is a memory filesystem in this port, so `prep.sh` now keeps it as
`/var/jb-store.tar` on the data volume: restored at boot, saved within about 20 seconds of a change. Wait half a
minute after installing something before restarting. If tweaks are present, the home screen restarts once after boot.

## iOS 26

Tried once on iOS 26.6.2 (`iPhone12,1`): it reached the home screen. Our libraries were refused as `arm64e.old` until
the `darwin/userland/env.sh` fix in this fork; with it the touch library loaded. Touch itself was not confirmed.

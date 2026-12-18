# Zyte Kernel Build

Automated build repository for the **Redmi 10 / 2022 / Prime (selene / MT6768)** kernel.

**Current release: `v1.0`** — see the [`VERSION`](VERSION) file (bump it there).

This repo contains **only the build tooling**. The kernel sources live in
[`TheGreatestTech/MT6768-Kernel-4.19`](https://github.com/TheGreatestTech/MT6768-Kernel-4.19)
and are cloned + patched at build time, so the kernel tree always stays pristine.

```
.
├── build.sh              # build + integration driver
├── patches/              # the integrations, as reviewable patches
├── .github/workflows/    # CI: clone kernel -> patch -> build -> release
└── source/               # kernel clone (not committed)
```

## What's in the kernel

| Component | Version |
|-----------|---------|
| Kernel | `MT6768-Kernel-4.19` @ `lineage-24.0` (4.19.325) |
| Root | [BakaSU](https://github.com/Baka-SU/BakaSU) (`main`), manual hook mode |
| SUSFS | v2.4.0 kernel side (`all-in-one` variant only) |
| NoMount | `maxsteeel/nomount` (`all-in-one` variant only) |
| Toolchain | Neutron Clang (downloaded automatically) |
| Version | `v1.0` (from the `VERSION` file; ends up in `uname -r`, the zip name, the GitHub release and Telegram) |
| Packaging | [AnyKernel3-selene](https://github.com/TheGreatestTech/AnyKernel3-selene) |

## Build it locally

```bash
# clone the kernel next to this repo (or let CI do it)
git clone --depth 1 --branch lineage-24.0 \
    https://github.com/TheGreatestTech/MT6768-Kernel-4.19.git source

# root only (BakaSU, manual hooks)
./build.sh --ci-integrate --variant root --clean --reconfig

# everything (BakaSU + SUSFS + NoMount)
./build.sh --ci-integrate --variant all-in-one --clean --reconfig

# pristine kernel, no root
./build.sh --clean --reconfig --variant base
```

`build.sh` fetches what it needs on its own: the Neutron Clang toolchain and the
AnyKernel3 template are downloaded/cloned if they are missing.

To check a **single file** without a full build:

```bash
./build.sh --compile fs/stat.o
```

It reuses the same config, toolchain flags and ccache wrapper as the full build, so a
file that compiles here compiles there.

### Component versions

The build resolves the upstream version of every component and shows it in the
release notes, the run summary and the Telegram post - no commit hashes needed:

| Component | Version | Source |
|-----------|---------|--------|
| BakaSU | `v4.2.0-rc3` | nearest tag in `Baka-SU/BakaSU@main` |
| SUSFS | `v2.4.0` | the SUSFS release the integration is based on |
| NoMount | `v2.3.1` | nearest tag in `maxsteeel/nomount@dev` |

`build.sh` finds them with `git describe --tags --abbrev=0` (the root clone is
deepened by 300 commits so the tag is reachable) and writes them to
`out/build-stats.json`, which the release body and the Telegram workflow read.

### Build progress

The compile step counts kbuild's own progress lines (`CC`, `AS`, `HOSTCC`) and shows
how far along the build really is:

```
# interactive terminal - live, in place
  35% ██████████░░░░░░░░░░░░░░░░  1187/3400  92 u/min  ETA 24m00s  drivers/gpu/drm/panel/panel-simple.o

# CI / piped output - one line per 5%, so the Actions log stays readable
  [ 35%] ███████░░░░░░░  1187/3400  92 u/min  ETA 24m00s  drivers/gpu/drm/panel/panel-simple.o
```

Only the new bytes of `out/build.log` are scanned, so the counter costs nothing even on a
20 MB log. The expected unit count is remembered from the last clean build
(`.build-logs/units-<variant>.txt`) - a clean selene all-in-one build is ~3.3k units.
Override it with `--units N` or `BUILD_UNITS=N`.

Output lands in `out/`:

* `out/arch/arm64/boot/Image.gz-dtb` - kernel + DTB + DTBO
* `out/Zyte-Kernel-*.zip` - AnyKernel3 flashable package
* `out/build.log` - full build log

## The integration is applied at build time

The BakaSU + SUSFS + NoMount integration touches ~26 kernel files. Committing it
would mean a 26-file merge conflict on every kernel update, so it lives in `patches/`
and is applied to the working tree when building:

```bash
./build.sh --ci-integrate-only    # clone root, apply patches, set up NoMount
./build.sh --reset                 # undo it again -> pristine kernel tree
```

`--reset` restores exactly the files the integration touches and leaves your own work
alone.

### Patches

| File | Purpose |
|------|---------|
| `bakasu_manual_hooks_4.19.selene.patch` | the 10 call sites BakaSU's `manual_hook_check.mk` requires (<https://bakasu.org/guide/manual-integrate>) |
| `susfs_patch_to_4.19.selene.patch` | SUSFS v2.4.0 kernel side, adapted to this tree |
| `susfs_patch_to_4.19.patch` | original upstream SUSFS patch, kept for reference - **not applied** |
| `susfs_inline_hooks_4.19.selene.patch` | the SUSFS-inline call sites BakaSU requires (incl. `ksu_handle_vfs_fstat`) |

## Versioning

The version lives in one file, [`VERSION`](VERSION):

```bash
echo "1.1" > VERSION     # v1.0 -> v1.1
```

It is used everywhere: `uname -r` (`...-ZyteKernel-v1.1`), the zip name, the GitHub
release tag/title and the Telegram post.

### Policy: the version follows the dependencies

The build compares the dependencies of this build with the ones of the last release.
They are remembered in [`dependencies.json`](dependencies.json):

```json
{
  "kernel": "1fbd52855444",
  "nomount": "v2.3.1",
  "patches": "dbd101b149bb02ae",
  "root": "v4.2.0-rc3",
  "susfs": "v2.4.0"
}
```

When **something changed** (a newer BakaSU, a newer NoMount, a new SUSFS, a new
kernel commit, or an edited patch) the version moves by one step:

```
1.0 → 1.1 → 1.2 → … → 1.9 → 1.10 → 2.0 → 2.1 → …
```

The minor part counts up to **10**, then the major part takes over. When nothing
changed, the version stays - the weekly rebuild is the same release with a new date.

| `version_bump` input | Effect |
|---|---|
| `auto` *(default)* | +0.1 when a dependency changed, otherwise keep the version |
| `major` | always the whole version: `1.9` → `2.0` - use it when you changed something yourself |
| `patch` | always the `auto` step, even when nothing changed |
| `none` | never touch the version |

* **Weekly rebuild, nothing changed** → `zyte-kernel-v1.0-<date>` (same version, new date)
* **BakaSU/NoMount moved** → `v1.1`, and `dependencies.json` is updated with it
* **A patch was edited** → `v1.1` too - `patches` is a SHA-256 fingerprint of the
  applied patch files, so a change to the integration is a dependency change even
  when no upstream version moved
* **You changed something** → dispatch with `major` → `v1` → `v2`

[`scripts/bump-version.sh`](scripts/bump-version.sh) does the bump and exports the new
version to `$GITHUB_ENV` for the release tag and Telegram. The new `VERSION` and
`dependencies.json` are committed back to the branch - if the push fails (two runs at
once), the build still succeeds with a warning.

## CI

`.github/workflows/build-kernel.yml` runs on schedule and on manual dispatch:

1. clones the kernel into `source/` - the branch tip by default, so a kernel
   update in the source repo is picked up automatically
2. downloads Neutron Clang, clones the AnyKernel3 template
3. `build.sh --ci-integrate-only` - patches the checkout
4. `build.sh --clean --reconfig --variant <variant>`
5. publishes `Zyte-Kernel-*.zip` as a GitHub Release

`workflow_dispatch` inputs: `neutron_tag` (compiler), `kernel_ref` (kernel branch/tag/commit),
`variant` (`all-in-one` / `root-nomount` / `root` / `base`), `version_bump`
(`none` / `patch` / `minor` / `major`), `jobs_count` (parallel make jobs, default `5`).

### A scheduled run only builds when something changed

The weekly run compares the dependencies of the current tree with the ones of the
last **successful** build, stored in [`dependencies.json`](dependencies.json):

| Dependency | What it is |
|---|---|
| `kernel` | the kernel commit that is being built |
| `root` | the BakaSU version |
| `nomount` | the NoMount version |
| `susfs` | the SUSFS version |
| `patches` | a fingerprint of the applied patch files |

When all of them are unchanged, nothing is built, no release is published and no
Telegram message is sent. A manual run always builds.

[`scripts/deps.py`](scripts/deps.py) is the single source for that set - the
version bumper uses the same script, so the two can never disagree.

The state is committed **after** the release is out, so a build that fails does
not advance it: `dependencies.json` always describes the last build that
actually shipped.

### Publishing releases

Releases are created by [`scripts/publish-release.sh`](scripts/publish-release.sh), not by
an action, because the 403s were opaque. It prints the token identity and the exact HTTP
response for every attempt, creates the tag through the Git Data API first, and falls back
to the second token if the first one cannot publish.

> **Gotcha:** `POST /releases` refuses with `403 Resource not accessible by integration`
> when the target commit touches `.github/workflows/` and the token has no *workflow*
> permission - and the built-in `GITHUB_TOKEN` **can never** be authorised for that.
> A classic PAT needs the `workflow` scope; a fine-grained PAT needs
> *Workflows: Read and write*. A tag-only probe does **not** catch this, which is why the
> preflight now creates a draft release too.

### BakaSU manager APK

The manager APK is **not** shipped with the release - the BakaSU team posts
fresh builds in their group, so the post and the release notes simply link
there:

* Telegram: <https://t.me/BakaSU_Grp/4>
* Release notes: the installation section points to the same topic

Take the `arm64-v8a` build (the MT6768 is arm64).

### MTP fix (f_fs ep0 read loop)

On selene, **MTP and PTP are implemented on top of FunctionFS** - the gadget exposes
`/dev/usb-ffs/mtp` and `/dev/usb-ffs/ptp` - so `ffs_ep0_read()` sits directly on the
MTP control path.

The upstream commit `b95bf0db4c38` ("usb: gadget: f_fs: Prevent deadlock during ep0 read
loop") rewrote that read loop to drop `ffs->mutex` before sleeping and re-evaluate the
state machine at a new `retry:` label. It was written against a 6.x `f_fs.c`; this 4.19
tree carries extra Android/MTK changes in the same file and the older 4.19 `setup_state`
machine.

With that commit in, the gadget flapped between `DISCONNECTED`, `CONNECTED` and
`CONFIGURED` every few seconds and the USB options in the phone stayed greyed out; the
host logged `device not accepting address, error -71` and `device descriptor read/64,
error -110`. The kernel tree the port uses (`mt6768-S` /
`creativchic/android_kernel_xiaomi_mt6768-k419`), where MTP works, does **not** carry the
commit.

So the kernel repository reverts it directly - commit `82ac245ee3f4` in
[`TheGreatestTech/MT6768-Kernel-4.19`](https://github.com/TheGreatestTech/MT6768-Kernel-4.19),
which restores the previous behaviour where the reader keeps `ffs->mutex` across the wait.
With the revert applied, `f_fs.c` is byte-identical to the known-good port kernel.

The fix lives in the kernel tree rather than in `patches/`, because upstream still carries
the broken commit: every time the OG repo is merged in, the revert has to survive that
merge, and a normal commit in the fork does that automatically.

### CI performance

* **ccache is real now** - `ccache-action` saves under `<key>-<timestamp>`, so the exact
  key never matches; `restore-keys` is what restores. It was missing, so every run
  recompiled everything. Keys are also variant/commit-agnostic so all builds share objects.
* **ccache is actually invoked** - kbuild with `LLVM=1` does `CC = clang` inside the kernel
  Makefile, and a makefile assignment beats the environment, so `CC="ccache clang"` was
  silently ignored and the compiler ran uncached (the log even said *"Not saving cache
  because no objects are cached"*). `build.sh` now puts a directory with `clang -> ccache`
  symlinks in front of the toolchain in `PATH`, which intercepts every compiler call.
* **Concurrency** cancels superseded runs (`cancel-in-progress`), and the job is capped at
  **120 min** instead of the 6 h default.
* **Shallow, adaptive kernel fetch** - depth 1 for the branch tip, deepening to
  50/200/1000 only when a specific commit is requested via `kernel_ref`.
* **5 make jobs on 4 vCPU** (`jobs_count`) - oversubscribed because kernel builds block on I/O.
* Artifacts are kept **30 days**; a build summary is written to the run page.

`notify-telegram.yml` posts the banner, build details and the zip to Telegram after every
successful build.

See [BUILD.md](BUILD.md) for the full details.

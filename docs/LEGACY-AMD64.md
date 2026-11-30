# Legacy AMD64 tooling

`build.sh` builds the historical CachyOS 7.3.1-1 kernel and matching headers
for Ubuntu 26.10 amd64. Packages are optimized for the build CPU; the builder
does not install them. On a suitable Ubuntu amd64 build host:

```bash
bash tools/ubuntu-26.10.sh
bash tests/static-check.sh
bash build.sh --prepare-only --output-dir output/prepare
bash build.sh --jobs 4 --output-dir output/packages
```

[`iso/build.sh`](../iso/build.sh) and [`tests/iso-vm.sh`](../tests/iso-vm.sh)
remain available for legacy installer and disposable VM work. The earlier
image and Secure Boot results apply to their recorded digests and do not
qualify SP12. For exact legacy commands, signing, recovery, configuration
history and evidence, see the
[previous guides](https://github.com/chropic/linux-chropic-psycachy/tree/21eec8287afe8de7734b9e2e48d11c5144906bcd/docs).

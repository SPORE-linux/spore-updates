<div align="center">

<img src=".github/assets/logo.png" width="84" height="84" alt="SPORE OS Updates">

# SPORE OS — OTA Updates Channel

### Official rolling patches, hotfixes, and system updates for SPORE OS

![Channel](https://shields.io)
![Latest Patch](https://shields.io)
![License](https://shields.io)

</div>

---

## Purpose

This repository serves as the **live OTA update source** for **SPORE OS**. Instead of waiting for full ISO rebuilds, incremental patches, UI refinements, icon fixes, and security updates are published here and delivered directly to installed systems.

- **Main Release Repository:** [`SPORE-linux/SPORE-OS-Alpha-0.0.3`](https://github.com)
- **Update Configuration:** `/etc/spore/update.json`

## Manual Check & Update

To check for available updates or launch the graphical updater on SPORE OS:

```bash
python3 /opt/spore/update/spore-update.py --check
python3 /opt/spore/update/spore-update-gui.py
```

## License

Protected under the same **Source-Available Personal Use License** ([LICENSE](LICENSE)) as the main SPORE OS repository.

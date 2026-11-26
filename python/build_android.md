Build from WSL/Linux with Buildozer. The Java BLE bridge source must be copied
alongside the spec because `android.add_src` references `java_src`.

```bash
mkdir -p ~/centrifuge_build
cp /mnt/d/source/EE2583-Centrifuge/python/android.py ~/centrifuge_build/main.py
cp /mnt/d/source/EE2583-Centrifuge/python/buildozer.spec ~/centrifuge_build/
cp -r /mnt/d/source/EE2583-Centrifuge/python/java_src ~/centrifuge_build/java_src
cd ~/centrifuge_build
buildozer -v android debug
cp bin/*.apk /mnt/d/source/EE2583-Centrifuge/
```

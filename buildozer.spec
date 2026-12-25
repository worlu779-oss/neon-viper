name: Build APK

on:
  workflow_dispatch:
  push:
    branches: [ main ]

jobs:
  build:
    runs-on: ubuntu-22.04
    steps:
      - uses: actions/checkout@v4

      - uses: actions/setup-python@v5
        with:
          python-version: '3.10'

      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '17'

      - name: Install dependencies
        run: |
          sudo apt-get update
          sudo apt-get install -y git zip unzip autoconf libtool pkg-config zlib1g-dev libncurses5-dev libncursesw5-dev libtinfo5 cmake libffi-dev libssl-dev aidl
          pip install --upgrade pip
          pip install buildozer==1.5.0 cython==0.29.37

      - name: Pin versions
        run: |
          sed -i 's/^requirements.*/requirements = python3,kivy==2.3.1/' buildozer.spec
          sed -i 's/^android.api.*/android.api = 34/' buildozer.spec
          sed -i 's/^android.minapi.*/android.minapi = 24/' buildozer.spec
          sed -i 's/^android.ndk.*/android.ndk = 26b/' buildozer.spec
          grep -q '^p4a.branch' buildozer.spec || sed -i '/^requirements/a p4a.branch = develop' buildozer.spec
          grep -E '^(requirements|p4a.branch|android.api|android.minapi|android.ndk)' buildozer.spec

      - name: Build APK
        run: yes | buildozer android debug

      - name: Upload APK
        uses: actions/upload-artifact@v4
        with:
          name: Neon-Viper-APK
          path: bin/*.apk

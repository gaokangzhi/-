[app]
title = 四国军棋
package.name = siguo
package.domain = org.junqi
source.dir = .
source.include_exts = py,ttc
version = 1.0
requirements = python3==3.10.12, hostpython3==3.10.12, pygame, pyjnius
orientation = landscape
fullscreen = 1
android.archs = arm64-v8a, armeabi-v7a
android.accept_sdk_license = True
android.skip_update = True
android.build_tools_version = 37.0.0
android.api = 33
android.minapi = 24

[buildozer]
log_level = 2
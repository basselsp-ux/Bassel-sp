[app]
title = Knight of Light
package.name = knightoflight
package.domain = org.mygame
source.dir = .
source.include_exts = py,png
version = 1.0
requirements = python3==3.11.9,hostpython3==3.11.9,pygame
orientation = landscape
fullscreen = 1
icon.filename = %(source.dir)s/icon.png
presplash.filename = %(source.dir)s/icon.png
android.presplash_color = #1c163c
android.archs = arm64-v8a, armeabi-v7a
android.accept_sdk_license = True

[buildozer]
log_level = 2
warn_on_root = 0

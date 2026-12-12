package com.eta.bthook;

import de.robv.android.xposed.IXposedHookLoadPackage;
import de.robv.android.xposed.XC_MethodReplacement;
import de.robv.android.xposed.XposedHelpers;
import de.robv.android.xposed.callbacks.XC_LoadPackage;

/**
 * 只 hook com.xiaomi.bluetooth 进程：
 * DeviceUtils.getRegion() 返回 "CN"，让 BluetoothHeadsetService.m3() 加载国内耳机支持列表。
 * 不改系统区域、不动 APK，关闭模块即恢复。
 */
public class Hook implements IXposedHookLoadPackage {
    private static final String TARGET_PKG = "com.xiaomi.bluetooth";
    private static final String BLUETOOTH_PKG = "com.android.bluetooth";

    @Override
    public void handleLoadPackage(XC_LoadPackage.LoadPackageParam lp) {
        if (lp == null) {
            return;
        }
        if (!TARGET_PKG.equals(lp.packageName) && !BLUETOOTH_PKG.equals(lp.packageName)) {
            return;
        }
        try {
            XposedHelpers.findAndHookMethod(
                    "com.android.bluetooth.ble.DeviceUtils",
                    lp.classLoader,
                    "getRegion",
                    new XC_MethodReplacement() {
                        @Override
                        protected Object replaceHookedMethod(MethodHookParam param) {
                            return "CN";
                        }
                    });
        } catch (Throwable ignored) {
        }
    }
}

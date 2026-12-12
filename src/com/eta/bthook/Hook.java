package com.eta.bthook;

import de.robv.android.xposed.IXposedHookLoadPackage;
import de.robv.android.xposed.XC_MethodHook;
import de.robv.android.xposed.XC_MethodReplacement;
import de.robv.android.xposed.XposedBridge;
import de.robv.android.xposed.XposedHelpers;
import de.robv.android.xposed.callbacks.XC_LoadPackage;

/**
 * 只注入 com.xiaomi.bluetooth / com.android.bluetooth 两个进程：
 *
 * 1) DeviceUtils.getRegion() 返回 "CN"，让 BluetoothHeadsetService.m3() 加载国内耳机支持列表，
 *    恢复系统级弹窗、通知与耳机设置入口；
 * 2) 屏蔽耳机固件更新：静默升级入口直接返回，在线版本通知不再回调，FirmwareUpdateActivity 打开即关闭。
 *
 * 不修改系统区域、不替换系统文件、不写持久化配置。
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
        hookRegion(lp.classLoader);
        hookOta(lp.classLoader);
    }

    private void hookRegion(ClassLoader cl) {
        try {
            XposedHelpers.findAndHookMethod(
                    "com.android.bluetooth.ble.DeviceUtils",
                    cl,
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

    /** 屏蔽固件更新：自动静默升级 + 在线版本通知 + 手动升级页。 */
    private void hookOta(ClassLoader cl) {
        try {
            Class<?> handler = XposedHelpers.findClass(
                    "com.android.bluetooth.ble.app.headset.FragmentHandler", cl);
            XposedBridge.hookAllMethods(handler, "startSilentUpgrade", new XC_MethodReplacement() {
                @Override
                protected Object replaceHookedMethod(MethodHookParam param) {
                    return null;
                }
            });
            XposedBridge.hookAllMethods(handler, "notifyOnlineVersion", new XC_MethodReplacement() {
                @Override
                protected Object replaceHookedMethod(MethodHookParam param) {
                    return null;
                }
            });
        } catch (Throwable ignored) {
        }
        try {
            Class<?> activity = XposedHelpers.findClass(
                    "com.android.bluetooth.ble.app.headset.ota.FirmwareUpdateActivity", cl);
            XposedBridge.hookAllMethods(activity, "onCreate", new XC_MethodHook() {
                @Override
                protected void afterHookedMethod(MethodHookParam param) {
                    try {
                        param.thisObject.getClass().getMethod("finish").invoke(param.thisObject);
                    } catch (Throwable ignored) {
                    }
                }
            });
        } catch (Throwable ignored) {
        }
    }
}

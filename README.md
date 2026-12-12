# Redmi Headset System FastConnect Hook

一个极小的 Xposed/LSPosed（Vector 兼容）模块，用于让**国际版 HyperOS** 把某些只在国区支持列表里的 Redmi/小米耳机当作系统原生耳机处理，从而恢复系统级弹窗、电量卡片和"耳机设置"入口。

> 本项目只 Hook 蓝牙扩展进程内的一个静态方法，**不修改系统区域、不修改机型标识、不替换任何系统文件**。

## 背景

HyperOS 的蓝牙扩展（`BluetoothExtension`，包名 `com.xiaomi.bluetooth`）里有一份内置的耳机支持表 `DeviceInfo.json`，其中每个设备带有 `international` 标记。建立支持列表的逻辑（`BluetoothHeadsetService.m3()`）大致是：

```java
String region = DeviceUtils.getRegion();          // 读取 ro.miui.region
if ("CN".equals(region) || TextUtils.isEmpty(region)) {
    this.f4995d.addAll(vector);                    // 国内条目（international=false）
}
if (Constants.f4252a) {                            // 国际版构建
    this.f4995d.addAll(vector2);                   // 国际条目（international=true）
}
```

结果：在国际版 ROM、区域又不在 CN 时，`international=false` 的国内耳机型号不会进入支持列表，`checkSupport` 直接返回空，系统就按普通 A2DP/HFP 耳机处理，没有弹窗、没有电量卡片、没有耳机设置页。

云端插件数据、本地 `micloudbluetooth.db` 里的支持表其实是包含这些型号的，卡点只在 `region` 这一句判断。

## 原理

只对 `com.xiaomi.bluetooth` / `com.android.bluetooth` 两个进程注入，把：

```java
com.android.bluetooth.ble.DeviceUtils.getRegion()
```

的返回值替换为 `"CN"`。于是 `m3()` 会按国内分支加载支持表，`checkSupport` 通过，系统原生流程（弹窗、通知、耳机设置 Activity）全部恢复。

不改 `ro.miui.region`，不改 `persist` 属性，不改其他应用看到的区域。

## 验证方式

Hook 生效后，`logcat` 里可以看到：

```
BluetoothHeadsetService: [checkSupport] info = <deviceId> feature = ...
BluetoothHeadsetService: [checkSupport] ... <deviceId>,<feature>
MultiFeatureManager: [checkSupport] deviceinfojson and clouddata check pass id=<deviceId>
```

不再出现 `headset mSupportDeviceId not support`。

## 适用条件

- HyperOS（Android 13 及以上均可尝试，本项目在 HyperOS 4 / Android 17 上验证）；
- 已安装可用的 Xposed 框架（Vector / LSPosed，需要 Zygisk 或等价注入能力）；
- 耳机本身在 ROM 内置的 `DeviceInfo.json` 中、且被标为国内条目。

## 构建

依赖：JDK、Android build-tools（`d8`、`apksigner`）、`python3`。

```bash
export BUILD_TOOLS=/path/to/android/build-tools          # 含 d8 与 lib/apksigner.jar
export KEYSTORE=$HOME/.android/eta-bthook.keystore        # 不存在会自动生成
./build.sh
```

产物：`out/bthook.apk`（已签名），以及 `out/AndroidManifest.xml`（脚本生成的最小二进制清单）。

`tools/mkaxml.py` 用纯 Python 生成二进制 AndroidManifest，避免依赖 `aapt2`；`stub/` 是编译期使用的 Xposed API 桩，不会被写进 dex。

## 安装

```bash
adb install -r out/bthook.apk
```

然后在 Xposed 管理器里启用模块，作用域勾选：

```
com.xiaomi.bluetooth
com.android.bluetooth
```

Vector 用户也可以直接用 CLI：

```bash
sh /data/adb/lspd/cli modules enable com.eta.bthook
sh /data/adb/lspd/cli scope set com.eta.bthook com.xiaomi.bluetooth/0 com.android.bluetooth/0
```

之后重启蓝牙进程（或重启手机）即可生效。

## 回滚

```bash
sh /data/adb/lspd/cli modules disable com.eta.bthook
```

或直接卸载 `com.eta.bthook`，重启蓝牙进程后恢复原状。模块不做任何持久化修改。

## 屏蔽固件更新（默认启用）

模块同时拦截系统侧三个入口：

| 入口 | 目标 | 行为 |
|---|---|---|
| 自动静默升级 | `FragmentHandler.startSilentUpgrade(...)` | 直接返回 |
| 在线版本回调 | `FragmentHandler.notifyOnlineVersion(...)` | 不再回调 |
| 手动升级页 | `FirmwareUpdateActivity.onCreate(...)` | 打开即关闭 |

还可以再加一层零代码的系统设置（一档）：

```bash
settings put global 'silentUpgrade<MAC 后五位>' false
```

例如设备 MAC 以 `8F:AF` 结尾时键名就是 `silentUpgrade8F:AF`。

> 二档（用 `pm disable` 禁用 `FirmwareUpdateActivity`）一般不会卡开机——Activity 不参与开机启动流程，风险主要在误禁用 service/receiver 组件。本模块已在进程内拦截，不需要二档。

需要临时升级耳机时：先禁用模块（`sh /data/adb/lspd/cli modules disable com.eta.bthook`），重启蓝牙进程，升级完成后再启用。

## 影响范围

- 仅注入 `com.xiaomi.bluetooth` / `com.android.bluetooth` 进程；
- 该进程内 `getRegion()` 的其他调用点（米家设备发现/配网、部分外设 OTA、区域化下载）会按 `CN` 分支运行；
- 不改变系统属性、不影响其他应用、不写持久化配置；
- 性能开销等同于每次调用多一次方法拦截，可忽略。

## 免责声明

本项目仅用于个人设备兼容性研究。修改系统行为存在风险，请自行评估并做好回滚准备。本项目不包含任何厂商固件、系统 APK 或云端资源。

## 自动发布（GitHub Actions）

`.github/workflows/release.yml` 在推送 `v*` 标签时自动构建并发布 Release（也可以手动 `workflow_dispatch` 指定 tag）。

签名一致性依赖两个仓库 Secret（Settings → Secrets and variables → Actions）：

| Secret | 内容 |
|---|---|
| `KEYSTORE_BASE64` | 发布用 keystore 的 base64，例如 `base64 -w0 release.keystore` |
| `KEYSTORE_PASSWORD` | keystore 与 key 的密码 |

未配置 `KEYSTORE_BASE64` 时，workflow 会生成临时签名（仅用于验证构建，不能覆盖安装已发布的版本）。

## License

MIT

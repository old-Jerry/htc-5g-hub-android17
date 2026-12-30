// SPDX-License-Identifier: GPL-2.0
#include <linux/gpio.h>
#include <linux/module.h>
#include <linux/of_gpio.h>
#include <linux/platform_device.h>

/* 只在启动时切换，禁止在数据传输或子系统重启过程中热切断。 */
static bool disable_sdx50m;
module_param(disable_sdx50m, bool, 0444);
static bool reset_held;
static bool wigig_held;

static int reject_status_write(const char *value, const struct kernel_param *kp)
{
	return -EPERM;
}

static const struct kernel_param_ops status_ops = {
	.set = reject_status_write,
	.get = param_get_bool,
};
module_param_cb(sdx50m_reset_held, &status_ops, &reset_held, 0444);
module_param_cb(wigig_en_low, &status_ops, &wigig_held, 0444);

static struct property rc_status = {
	.name = "status", .value = "disabled", .length = sizeof("disabled"),
};
static struct property proxy_status = {
	.name = "status", .value = "disabled", .length = sizeof("disabled"),
};

/* 在平台设备创建前核对实际加载的设备树，包括外部模板提供的 DTB。 */
static int __init rtx_prepare(void)
{
	struct device_node *rc, *mhi, *bridge, *parent, *mdm, *proxy;
	int ret = -ENODEV;

	if (!disable_sdx50m)
		return 0;
	rc = of_find_node_by_path("pci-domain1");
	mhi = of_find_node_by_path("mhi0");
	bridge = of_get_parent(mhi);
	parent = of_get_parent(bridge);
	mdm = mhi ? of_parse_phandle(mhi, "esoc-0", 0) : NULL;
	proxy = of_find_compatible_node(NULL, NULL, "qcom,ipa-mhi-proxy");
	if (!rc || parent != rc || !mdm || !proxy ||
	    !of_device_is_compatible(rc, "qcom,pci-msm") ||
	    !of_device_is_compatible(mdm, "qcom,ext-sdx50m") ||
	    of_property_match_string(mdm, "qcom,mdm-link-info",
				     "0305_01.01.00") != 0)
		goto out;

	ret = of_update_property(rc, &rc_status);
	if (!ret)
		ret = of_update_property(proxy, &proxy_status);
out:
	of_node_put(proxy);
	of_node_put(mdm);
	of_node_put(parent);
	of_node_put(bridge);
	of_node_put(mhi);
	of_node_put(rc);
	if (ret) {
		pr_err("rtx: 无法隔离 X50 的 PCIe 和代理设备 (%d)\n", ret);
		disable_sdx50m = false;
	}
	return ret;
}
postcore_initcall(rtx_prepare);

/* 与原厂 sdx50m_power_down 的电平一致，保留驱动绑定以持续占用引脚。 */
int rtx_hold_sdx50m(struct platform_device *pdev)
{
	struct device_node *np = pdev->dev.of_node;
	enum of_gpio_flags flags;
	int gpio, ret;

	if (!disable_sdx50m || !of_device_is_compatible(np, "qcom,ext-sdx50m") ||
	    of_property_match_string(np, "qcom,mdm-link-info",
				     "0305_01.01.00") != 0)
		return 0;
	/* 按原厂强制关机顺序，先撤销 AP 的开机请求，再保持复位。 */
	gpio = of_get_named_gpio(np, "qcom,ap2mdm-status-gpio", 0);
	if (gpio < 0)
		return gpio;
	ret = devm_gpio_request_one(&pdev->dev, gpio, GPIOF_OUT_INIT_LOW,
				    "rtx-x50-status");
	if (ret)
		return ret;
	gpio = of_get_named_gpio_flags(np, "qcom,ap2mdm-soft-reset-gpio",
				       0, &flags);
	if (gpio < 0)
		return gpio;
	ret = devm_gpio_request_one(&pdev->dev, gpio,
			(flags & OF_GPIO_ACTIVE_LOW) ? GPIOF_OUT_INIT_HIGH :
			GPIOF_OUT_INIT_LOW, "rtx-x50-reset");
	if (ret)
		return ret;
	reset_held = true;
	dev_info(&pdev->dev, "保持 SDX50M 复位，跳过 eSOC 注册\n");
	return 1;
}

static int rtx_wigig_probe(struct platform_device *pdev)
{
	int gpio, ret;

	gpio = of_get_named_gpio(pdev->dev.of_node, "qcom,wigig-en", 0);
	if (gpio < 0)
		return gpio;
	ret = devm_gpio_request_one(&pdev->dev, gpio, GPIOF_OUT_INIT_LOW,
				    "rtx-wigig-off");
	if (!ret)
		wigig_held = true;
	return ret;
}

static const struct of_device_id rtx_wigig_match[] = {
	{ .compatible = "qcom,wil6210" }, {}
};

static struct platform_driver rtx_wigig = {
	.probe = rtx_wigig_probe,
	.driver = {
		.name = "rtx-wigig-off",
		.of_match_table = rtx_wigig_match,
	},
};
builtin_platform_driver(rtx_wigig);

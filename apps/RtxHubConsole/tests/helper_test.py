"""只在临时目录运行助手，替代网络命令和硬件节点。"""
from pathlib import Path
import subprocess
import tempfile
import unittest

HELPER = Path(__file__).resolve().parents[3] / 'lineage24/device/htc/rtx/hub/rtx-hub.sh'


class HelperTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        self.script = HELPER.read_text().replace('iptables-restore', 'mock_restore').replace('PATH=/system/bin', 'PATH=/usr/bin:/bin').replace(
            'fan=/sys/class/htc_fan/max31760', 'fan=.').replace(
            "set -efu", '''set -efu
iptables() { echo "$*" >> calls; case " $* " in *" -C "*) return 1;; esac; }
mock_restore() { cat > transaction; test ! -e fail; }''')

    def run_helper(self, data):
        return subprocess.run(['/bin/sh', '-c', self.script], input=data, cwd=self.dir,
                              text=True, capture_output=True, timeout=5)

    def test_transaction(self):
        result = self.run_helper('apply\ntcp 443 192.168.1.7 8443\nudp 53 172.16.0.9 53\nend\n')
        self.assertEqual(result.stdout, 'OK\n', result.stderr)
        batch = (self.dir / 'transaction').read_text()
        self.assertEqual(batch.count('COMMIT'), 1)
        self.assertIn('-F RTX_HUB\n', batch)
        self.assertNotIn('-F PREROUTING', batch)
        self.assertIn('-p tcp --dport 443 -j DNAT --to-destination 192.168.1.7:8443', batch)
        self.assertIn('-p udp --dport 53', batch)
        self.assertEqual(self.run_helper('apply\nend\n').returncode, 0)
        self.assertNotIn('DNAT', (self.dir / 'transaction').read_text())
        (self.dir / 'fail').touch()
        self.assertNotEqual(self.run_helper('apply\nend\n').returncode, 0)

    def test_invalid(self):
        for rule in ['tcp 0 10.0.1.1 80', 'udp 1234 10.0.0.1 65536', 'tcp 1 127.0.0.1 80',
                     'tcp 80 10.1.1.1 80\ntcp 80 10.1.1.2 90', 'udp 443 10.1..1 443',
                     'tcp 80 10.1.1.1 80;touch bad', 'tcp 80 $(touch bad) 1',
                     'tcp 80 10.0.0.1 1\nCOMMIT', 'tcp 1 10.0.0.1 01']:
            self.assertNotEqual(self.run_helper('apply\n' + rule + '\nend\n').returncode, 0, rule)
        self.assertNotEqual(self.run_helper('apply\ntcp 80 10.0.0.1 80\n').returncode, 0)
        self.assertFalse(list(self.dir.iterdir()))

    def test_fan(self):
        for n in ['0', '63', '256', 'a1', '64;id']:
            self.assertNotEqual(self.run_helper('fan ' + n + '\n').returncode, 0)
        self.assertFalse(list(self.dir.iterdir()))
        (self.dir / 'power_control').write_text('1\n')
        # 模拟节点不会像驱动一样转换回读值，必须回退自动模式。
        self.assertNotEqual(self.run_helper('fan 160\n').returncode, 0)
        self.assertEqual((self.dir / 'pwm_control').read_text(), 'a0\n')
        self.assertEqual((self.dir / 'control_mode').read_text(), '0\n')


if __name__ == '__main__':
    unittest.main()

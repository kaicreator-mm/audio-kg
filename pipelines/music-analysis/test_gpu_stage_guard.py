"""Resource guard regression; no GPU inference or real sleep."""
import pathlib,unittest
from unittest.mock import patch
import unified
class StageGuard(unittest.TestCase):
    def check(self,seq):
        with patch('unified.guard',side_effect=seq) as g,patch('unified.time.sleep') as sleep:
            unified.gpu_stage_guard(pathlib.Path('.'),'date')
            return g.call_count,sleep.call_count
    def test_initial_idle(self):
        self.assertEqual(self.check([None]*3),(3,2))
    def test_transient_and_consecutive(self):
        busy=RuntimeError('GPU_BUSY_OR_UNKNOWN')
        self.assertEqual(self.check([None,busy,None,None,busy,None,None,None]),(8,7))
    def test_bound_permanent_busy(self):
        with patch('unified.guard',side_effect=RuntimeError('GPU_BUSY_OR_UNKNOWN')) as g,patch('unified.time.sleep') as sleep:
            with self.assertRaisesRegex(RuntimeError,'GPU_BUSY_OR_UNKNOWN'):unified.gpu_stage_guard(pathlib.Path('.'),'date')
            self.assertEqual((g.call_count,sleep.call_count),(30,29))
    def test_window_or_disk_not_retried(self):
        for msg in ('WINDOW_CLOSED','DISK_GUARD','OTHER'):
            with patch('unified.guard',side_effect=[None,RuntimeError(msg)]) as g,patch('unified.time.sleep'):
                with self.assertRaisesRegex(RuntimeError,msg):unified.gpu_stage_guard(pathlib.Path('.'),'date')
                self.assertEqual(g.call_count,2)
    def test_worker_not_called_when_busy(self):
        with patch('unified.gpu_stage_guard',side_effect=RuntimeError('GPU_BUSY_OR_UNKNOWN')),patch('unified.run') as run:
            with self.assertRaises(RuntimeError):unified.worker('py','omni','root','in','out','run','date')
            run.assert_not_called()
    def test_worker_failure_not_retried(self):
        with patch('unified.gpu_stage_guard'),patch('unified.run',side_effect=ValueError('failure')) as run:
            with self.assertRaises(ValueError):unified.worker('py','omni','root','in','out','run','date')
            self.assertEqual(run.call_count,1)
if __name__=='__main__':unittest.main()

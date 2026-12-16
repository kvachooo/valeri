import tempfile, unittest
from pathlib import Path
import runtime

class RuntimeTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.old_db,self.old_ws=runtime.DB,runtime.WORKSPACE
        runtime.DB=Path(self.tmp.name)/"jobs.db"
        runtime.WORKSPACE=Path(self.tmp.name)/"workspace"
    def tearDown(self):
        runtime.DB,runtime.WORKSPACE=self.old_db,self.old_ws
        self.tmp.cleanup()
    def test_queue_worker(self):
        jid=runtime.enqueue("calculate: 125*1.18")
        runtime.worker(once=True)
        row=next(x for x in runtime.list_jobs() if x["id"]==jid)
        self.assertEqual(row["status"],"completed")
        self.assertIn("147.5",row["result"])
    def test_note_write(self):
        jid=runtime.enqueue("note: milestone one")
        runtime.worker(once=True)
        row=next(x for x in runtime.list_jobs() if x["id"]==jid)
        self.assertEqual(row["status"],"completed")
        self.assertEqual((runtime.WORKSPACE/"task_note.txt").read_text(),"milestone one")
    def test_reject_unsafe_expression(self):
        with self.assertRaises(Exception):
            runtime.safe_calculate("__import__('os').system('echo bad')")
    def test_unsupported_task_fails(self):
        jid=runtime.enqueue("delete everything")
        runtime.worker(once=True)
        row=next(x for x in runtime.list_jobs() if x["id"]==jid)
        self.assertEqual(row["status"],"failed")

if __name__=="__main__": unittest.main()

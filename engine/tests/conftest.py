import os
import tempfile

# before anything of ClipChaser is imported: no test may ever reach the streamer's own data
os.environ["CLIPCHASER_DATA"] = tempfile.mkdtemp(prefix="clipchaser-test-")

# Minimal reproduction: ProcessPoolExecutor(max_workers=8, max_tasks_per_child=20), spawn, 400 tasks
import sys, time
from concurrent.futures import ProcessPoolExecutor, as_completed
import multiprocessing as mp
def work(i):
    time.sleep(0.02); return i
if __name__ == "__main__":
    ctx = mp.get_context("spawn")
    done = 0; t = time.time()
    with ProcessPoolExecutor(max_workers=8, max_tasks_per_child=int(sys.argv[1]), mp_context=ctx) as ex:
        futs = [ex.submit(work, i) for i in range(400)]
        for f in as_completed(futs):
            done += 1
            open("count.txt","w").write(str(done))
    print("finished", done, round(time.time()-t, 1))

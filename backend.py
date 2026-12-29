import asyncio
import itertools

COST = 3


class OutOfCredits(Exception):
    pass


class Backend:
    def __init__(self, step=0.15):
        self.step = step
        self.credits = {"ana": 10, "ben": 2}
        self.jobs, self.by_key, self.tasks, self.ids = {}, {}, set(), itertools.count(1)

    def start(self, user, brief, network, key):
        if (user, key) in self.by_key:
            return self.by_key[user, key]
        if self.credits.get(user, 0) < COST:
            raise OutOfCredits
        self.credits[user] -= COST
        job = {"id": f"job-{next(self.ids)}", "user": user, "brief": brief, "network": network, "state": "working", "percent": 0,
               "text": "", "error": "", "scheduled_for": ""}
        self.jobs[job["id"]] = self.by_key[user, key] = job
        task = asyncio.get_running_loop().create_task(self._work(job))
        self.tasks.add(task)
        task.add_done_callback(self.tasks.discard)
        return job

    async def _work(self, job):
        for percent in (25, 50, 75):
            await asyncio.sleep(self.step)
            job["percent"] = percent
            if percent == 50 and "[fail]" in job["brief"]:
                self.credits[job["user"]] += COST
                job.update(state="failed", error="Generation failed. Your credits were returned.")
                return
        await asyncio.sleep(self.step)
        job.update(state="ready", percent=100, text=f"Draft for {job['network']}: {job['brief']}")

    def get(self, user, job_id):
        job = self.jobs.get(job_id)
        return job if job and job["user"] == user else None

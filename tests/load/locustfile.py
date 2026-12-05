import uuid

from locust import HttpUser, SequentialTaskSet, task


class BlogTasks(SequentialTaskSet):
    @task(1)
    def publish_and_read_post(self):
        with self.client.post(
            "/posts",
            json={"author": self.user.username, "title": "Campus update"},
            name="POST /posts",
            catch_response=True,
        ) as response:
            if response.status_code != 201:
                response.failure("Expected HTTP 201")
                return
            try:
                post_id = response.json()["id"]
            except (ValueError, KeyError, TypeError):
                response.failure("Creation response does not contain a post ID")
                return
            if type(post_id) is not int:
                response.failure("Expected an integer post ID")
                return

        self.client.get(f"/posts/{post_id}", name="GET /posts/:id")

    @task(5)
    def read_posts(self):
        self.client.get("/posts", name="GET /posts")

    @task(3)
    def read_first_post(self):
        self.client.get("/posts/1", name="GET /posts/1")


class BlogUser(HttpUser):
    tasks = [BlogTasks]

    def on_start(self):
        self.username = f"user_{uuid.uuid4()}"

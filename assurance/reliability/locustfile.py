import uuid
from locust import HttpUser, task, between


class BankingUser(HttpUser):
    wait_time = between(0.5, 1.5)

    @task(3)
    def check_balance(self):
        self.client.get(
            "/accounts/LOAD001",
            name="/accounts/[id]"
        )

    @task(1)
    def transfer_money(self):
        self.client.post("/transfer", json={
            "transaction_id": "LOAD-" + uuid.uuid4().hex,
            "sender": "LOAD001",
            "receiver": "LOAD002",
            "amount": 100
        })

    @task(1)
    def reverse_transfer(self):
        self.client.post("/transfer", json={
            "transaction_id": "LOAD-" + uuid.uuid4().hex,
            "sender": "LOAD002",
            "receiver": "LOAD001",
            "amount": 100
        })

    @task(1)
    def health_check(self):
        self.client.get("/health")

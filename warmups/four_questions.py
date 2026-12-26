"""For four questions, print where the answering chunk ranks: dense, keyword, and fused at depth 50 and 10."""
from sourcebook.retrieve import dense, keyword, rrf

QUESTIONS = {
    "What is CVE-2021-25741?": "concepts/workloads/pods/user-namespaces#10",
    "My container keeps crashing, and takes longer to come back each time. Why?": "concepts/workloads/pods/pod-lifecycle#15",
    "How long does Kubernetes wait before it force-kills a pod that is shutting down?": "concepts/workloads/pods/pod-termination#4",
    "Which pods get killed first when a node runs out of memory?": "concepts/workloads/pods/pod-qos#1",
}


def rank(chunk_id: str, ranking: list[str]) -> str:
    return str(ranking.index(chunk_id) + 1) if chunk_id in ranking else "-"


for question, answer in QUESTIONS.items():
    print(question)
    for depth in (50, 10):
        by_dense, by_keyword = dense(question, depth), keyword(question, depth)
        fused = [chunk_id for chunk_id, _ in rrf([by_dense, by_keyword])]
        both = len(set(by_dense) & set(by_keyword))
        print(
            f"  depth {depth:>2}: dense {rank(answer, by_dense):>3}  keyword {rank(answer, by_keyword):>3}"
            f"  fused {rank(answer, fused):>3}  in both lists: {both}"
        )

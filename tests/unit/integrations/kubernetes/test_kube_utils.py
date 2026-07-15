"""Tests for Kubernetes utility functions."""

from kubernetes import client as k8s_client

from zenml.integrations.kubernetes import kube_utils


class _BatchApi:
    def __init__(self, job: k8s_client.V1Job) -> None:
        self.job = job

    def read_namespaced_job(
        self, name: str, namespace: str
    ) -> k8s_client.V1Job:
        return self.job


class _CoreApi:
    def __init__(self, pods: list[k8s_client.V1Pod]) -> None:
        self.pods = pods

    def list_namespaced_pod(
        self, namespace: str, label_selector: str, **_: object
    ) -> k8s_client.V1PodList:
        return k8s_client.V1PodList(items=self.pods)


def _job(suspend: bool) -> k8s_client.V1Job:
    return k8s_client.V1Job(
        spec=k8s_client.V1JobSpec(
            suspend=suspend,
            template=k8s_client.V1PodTemplateSpec(
                spec=k8s_client.V1PodSpec(
                    containers=[
                        k8s_client.V1Container(name="main", image="image")
                    ],
                    restart_policy="Never",
                )
            ),
        )
    )


def test_get_pod_failure_details_includes_container_and_pod_details() -> None:
    """Test that pod failure details include container and pod state."""
    pod = k8s_client.V1Pod(
        status=k8s_client.V1PodStatus(
            reason="Evicted",
            message="Pod exceeded its memory limit.",
            container_statuses=[
                k8s_client.V1ContainerStatus(
                    name="main",
                    image="step-image",
                    image_id="step-image-id",
                    ready=False,
                    restart_count=0,
                    state=k8s_client.V1ContainerState(
                        terminated=k8s_client.V1ContainerStateTerminated(
                            exit_code=137,
                            reason="OOMKilled",
                        )
                    ),
                )
            ],
        )
    )

    assert kube_utils.get_pod_failure_details(pod, "main") == (
        "container failure reason: OOMKilled, exit_code=137; "
        "pod failure reason: Evicted, message=Pod exceeded its memory limit."
    )


def test_get_pod_failure_details_returns_none_on_unexpected_data() -> None:
    """Test that failure detail extraction is best-effort."""
    failure_details = kube_utils.get_pod_failure_details(
        object(), "main"  # type: ignore[arg-type]
    )

    assert failure_details is None


def test_check_job_status_reports_suspended_job_as_provisioning() -> None:
    """Test that suspended jobs are not reported as running."""
    status, _ = kube_utils.check_job_status(
        batch_api=_BatchApi(_job(suspend=True)),
        core_api=_CoreApi([]),
        namespace="default",
        job_name="step-job",
    )

    assert status == kube_utils.JobStatus.PROVISIONING


def test_check_job_status_reports_pending_pods_as_provisioning() -> None:
    """Test that jobs waiting for pods are not reported as running."""
    status, _ = kube_utils.check_job_status(
        batch_api=_BatchApi(_job(suspend=False)),
        core_api=_CoreApi(
            [
                k8s_client.V1Pod(
                    status=k8s_client.V1PodStatus(
                        phase=kube_utils.PodPhase.PENDING.value
                    )
                )
            ]
        ),
        namespace="default",
        job_name="step-job",
    )

    assert status == kube_utils.JobStatus.PROVISIONING


def test_check_job_status_reports_running_pods_as_running() -> None:
    """Test that jobs with a running pod are reported as running."""
    status, _ = kube_utils.check_job_status(
        batch_api=_BatchApi(_job(suspend=False)),
        core_api=_CoreApi(
            [
                k8s_client.V1Pod(
                    status=k8s_client.V1PodStatus(
                        phase=kube_utils.PodPhase.RUNNING.value
                    )
                )
            ]
        ),
        namespace="default",
        job_name="step-job",
    )

    assert status == kube_utils.JobStatus.RUNNING

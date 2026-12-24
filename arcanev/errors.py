class ArcaneVError(Exception):
    pass


class InvalidProgram(ArcaneVError):
    pass


class InvalidSetting(ArcaneVError):
    pass


class BackendUnavailable(ArcaneVError):
    pass


class ExecutionFailed(ArcaneVError):
    pass

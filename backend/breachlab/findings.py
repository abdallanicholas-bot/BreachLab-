from .storage import now


def finding(title, detail, severity, confidence, evidence, source, step):
    return dict(title=title, detail=detail, severity=severity, confidence=confidence,
                evidence=evidence, source=source, timestamp=now(), next_step=step)

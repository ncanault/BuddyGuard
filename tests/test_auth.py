import time

import pytest

from buddyguard.auth import TOTP_STEP, Auth, AuthError, LockedError, totp

PASSWORD = "correct horse battery"


class Clock:
    def __init__(self):
        self.t = 1_800_000_000.0

    def __call__(self):
        return self.t


def code(secret, clock, offset=0):
    return totp(secret, int(clock() // TOTP_STEP) + offset)


@pytest.fixture
def setup(tmp_path):
    clock = Clock()
    auth = Auth(tmp_path / "auth.json", session_days=1, now=clock)
    secret, recovery = auth.prepare(PASSWORD)
    assert auth.confirm(code(secret, clock))
    clock.t += TOTP_STEP * 2
    return auth, secret, recovery, clock


def test_totp_matches_rfc6238_vector():
    # Vecteur SHA-1 de la RFC 6238, tronqué à 6 chiffres : T = 59 s.
    secret = "GEZDGNBVGY3TQOJQGEZDGNBVGY3TQOJQ"
    assert totp(secret, 59 // 30) == "287082"


def test_inactive_until_code_is_confirmed(tmp_path):
    auth = Auth(tmp_path / "auth.json")
    assert not auth.enabled
    auth.prepare(PASSWORD)
    assert not auth.enabled
    assert not auth.confirm("000000") or auth.enabled


def test_short_password_is_refused(tmp_path):
    with pytest.raises(AuthError):
        Auth(tmp_path / "auth.json").prepare("court")


def test_login_needs_both_factors(setup):
    auth, secret, _, clock = setup
    with pytest.raises(AuthError):
        auth.login("mauvais mot de passe", code(secret, clock))
    with pytest.raises(AuthError):
        auth.login(PASSWORD, "000000")
    token, expires = auth.login(PASSWORD, code(secret, clock))
    assert auth.check(token)
    assert expires == clock() + 86400
    assert not auth.check("autre")
    assert not auth.check(None)


def test_wrong_password_does_not_burn_the_code(setup):
    auth, secret, _, clock = setup
    current = code(secret, clock)
    with pytest.raises(AuthError):
        auth.login("mauvais mot de passe", current)
    auth.login(PASSWORD, current)


def test_code_cannot_be_replayed(setup):
    auth, secret, _, clock = setup
    current = code(secret, clock)
    auth.login(PASSWORD, current)
    with pytest.raises(AuthError):
        auth.login(PASSWORD, current)


def test_neighbouring_time_step_is_accepted(setup):
    auth, secret, _, clock = setup
    auth.login(PASSWORD, code(secret, clock, offset=1))


def test_recovery_code_works_once(setup):
    auth, _, recovery, _ = setup
    auth.login(PASSWORD, recovery[0].upper())
    with pytest.raises(AuthError):
        auth.login(PASSWORD, recovery[0])
    assert auth.recovery_left() == len(recovery) - 1


def test_lock_after_repeated_failures(setup):
    auth, secret, _, clock = setup
    for _ in range(5):
        with pytest.raises(AuthError):
            auth.login("mauvais", "000000", "10.0.0.9")
    with pytest.raises(LockedError):
        auth.login(PASSWORD, code(secret, clock), "10.0.0.9")
    # Une autre adresse n'est pas bloquée, et le verrou finit par tomber.
    auth.login(PASSWORD, code(secret, clock), "10.0.0.7")
    clock.t += 301
    auth.login(PASSWORD, code(secret, clock), "10.0.0.9")


def test_session_expires_and_logout(setup):
    auth, secret, _, clock = setup
    token, _ = auth.login(PASSWORD, code(secret, clock))
    auth.logout(token)
    assert not auth.check(token)
    clock.t += TOTP_STEP
    token, _ = auth.login(PASSWORD, code(secret, clock))
    clock.t += 86401
    assert not auth.check(token)


def test_file_is_private_and_reloaded(setup, tmp_path):
    auth, secret, _, clock = setup
    path = tmp_path / "auth.json"
    assert path.stat().st_mode & 0o777 == 0o600
    assert "correct horse" not in path.read_text()
    token, _ = auth.login(PASSWORD, code(secret, clock))
    # Un autre processus (la ligne de commande) ferme toutes les sessions.
    time.sleep(0.01)
    Auth(path, now=clock).logout_all()
    assert not auth.check(token)

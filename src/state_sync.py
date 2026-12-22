"""
Stock Radar - Persistent Cloud State Sync (GitHub Contents API)
GitHub Actions 무상태(Stateless) 실행 환경에서 트레일링 스탑 고점(HWM)·2회 연속 손절 카운트·
체결 감사 로그가 초기화되지 않도록 영구 보존 & Streamlit 관리자실과 실시간 공유합니다.
"""

import base64
import json
import os
import shutil
import subprocess
import tempfile
import threading
import time
import requests

GITHUB_REPO = "asafire777-git/stock-radar"
_BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_GIT_SYNC_LOCK = threading.Lock()


def _get_sync_token() -> str:
    for env_k in ("GITHUB_PAT", "GITHUB_TOKEN"):
        v = os.environ.get(env_k, "").strip()
        if v:
            return v
    try:
        import streamlit as st
        if hasattr(st, "secrets"):
            if "github" in st.secrets and "token" in st.secrets["github"]:
                return str(st.secrets["github"]["token"]).strip()
            if "GITHUB_PAT" in st.secrets:
                return str(st.secrets["GITHUB_PAT"]).strip()
    except Exception:
        pass
    return ""


def _headers(tok: str) -> dict:
    return {
        "Authorization": f"Bearer {tok}",
        "Accept": "application/vnd.github+json",
        "Cache-Control": "no-cache",
        "X-GitHub-Api-Version": "2022-11-28",
    }


def load_cloud_json(repo_path: str):
    """GitHub 저장소에 영구 저장된 JSON 상태 로드 (인증 API 실시간 우선 → 미인증 시 Raw CDN 폴백)"""
    # 1) 인증 Contents API 최우선 (GitHub Actions 등: Fastly 5분 CDN 캐시 지연 없이 100% 최신 상태 보장!)
    tok = _get_sync_token()
    if tok:
        url = f"https://api.github.com/repos/{GITHUB_REPO}/contents/{repo_path}?ref=main"
        try:
            r = requests.get(url, headers=_headers(tok), timeout=6)
            if r.status_code == 200:
                content_b64 = r.json().get("content", "")
                if content_b64:
                    raw = base64.b64decode(content_b64).decode("utf-8")
                    return json.loads(raw)
        except Exception:
            pass

    # 2) 토큰 없는 공개 조회 폴백 (Raw CDN)
    raw_url = f"https://raw.githubusercontent.com/{GITHUB_REPO}/main/{repo_path}?t={int(time.time() * 1000)}"
    try:
        r_raw = requests.get(raw_url, headers={"Cache-Control": "no-cache"}, timeout=5)
        if r_raw.status_code == 200 and r_raw.text.strip():
            return json.loads(r_raw.text)
    except Exception:
        pass
    return None


def _save_cloud_json_via_git_worktree(repo_path: str, payload_obj, commit_msg: str) -> bool:
    """
    로컬 PC(PC 0.1초 초단타 엔진 등)에 GITHUB_PAT가 없을 때,
    메인 작업 디렉터리를 전혀 건드리지 않는 임시 git worktree로 origin/main과 안전 병합·푸시.
    """
    if repo_path != "data/autotrader_logs.json":
        return False
    if not os.path.isdir(os.path.join(_BASE_DIR, ".git")):
        return False

    def _run(args, cwd=_BASE_DIR, timeout=15):
        return subprocess.run(
            ["git"] + args,
            cwd=cwd,
            capture_output=True,
            text=True,
            timeout=timeout,
            encoding="utf-8",
            errors="ignore",
        )

    with _GIT_SYNC_LOCK:
        for attempt in range(2):
            wt_dir = tempfile.mkdtemp(prefix="nstock_sync_")
            try:
                if _run(["fetch", "origin", "main"]).returncode != 0:
                    return False
                if _run(["worktree", "add", "--detach", wt_dir, "origin/main"]).returncode != 0:
                    return False

                target_fp = os.path.join(wt_dir, *repo_path.split("/"))
                merged = payload_obj
                if isinstance(payload_obj, list) and os.path.exists(target_fp):
                    try:
                        with open(target_fp, "r", encoding="utf-8") as f:
                            remote_list = json.load(f)
                        if isinstance(remote_list, list):
                            seen = {}
                            for item in remote_list + payload_obj:
                                k = (
                                    str(item.get("order_no", "")),
                                    str(item.get("code", "")),
                                    str(item.get("action", "")),
                                    str(item.get("timestamp", ""))[:16],
                                )
                                seen[k] = item
                            merged = sorted(seen.values(), key=lambda x: str(x.get("timestamp", "")))[-300:]
                    except Exception:
                        pass

                os.makedirs(os.path.dirname(target_fp), exist_ok=True)
                with open(target_fp, "w", encoding="utf-8") as f:
                    json.dump(merged, f, ensure_ascii=False, indent=2)

                if _run(["add", repo_path], cwd=wt_dir).returncode != 0:
                    return False
                diff_chk = _run(["diff", "--cached", "--quiet"], cwd=wt_dir)
                if diff_chk.returncode == 0:
                    return True  # 이미 동일 내용 반영됨
                if _run(["commit", "-m", commit_msg], cwd=wt_dir).returncode != 0:
                    return False
                push_res = _run(["push", "origin", "HEAD:main"], cwd=wt_dir, timeout=20)
                if push_res.returncode == 0:
                    return True
            except Exception:
                pass
            finally:
                try:
                    _run(["worktree", "remove", "--force", wt_dir])
                except Exception:
                    pass
                shutil.rmtree(wt_dir, ignore_errors=True)
            time.sleep(0.8)
    return False


def save_cloud_json(repo_path: str, payload_obj, commit_msg: str = "chore(state): persist autotrader state [skip ci]") -> bool:
    """
    JSON 상태를 GitHub 저장소에 영구 커밋 ([skip ci]로 불필요한 액션 재실행 방지).
    - 1순위: GITHUB_PAT/GITHUB_TOKEN 기반 GitHub Contents API (409/422 SHA 충돌 시 최대 3회 재시도)
    - 2순위: 로컬 PC(토큰 미설정)에서 매매 로그 저장 시 격리된 임시 git worktree로 자동 동기화
    """
    tok = _get_sync_token()
    if not tok:
        return _save_cloud_json_via_git_worktree(repo_path, payload_obj, commit_msg)
    base_url = f"https://api.github.com/repos/{GITHUB_REPO}/contents/{repo_path}"
    b64 = base64.b64encode(json.dumps(payload_obj, ensure_ascii=False, indent=2).encode("utf-8")).decode("ascii")

    for attempt in range(3):
        try:
            sha = None
            r_get = requests.get(f"{base_url}?t={int(time.time() * 1000)}", headers=_headers(tok), timeout=6)
            if r_get.status_code == 200:
                sha = r_get.json().get("sha")
            body = {"message": commit_msg, "content": b64}
            if sha:
                body["sha"] = sha
            r_put = requests.put(base_url, headers=_headers(tok), json=body, timeout=8)
            if r_put.status_code in (200, 201):
                return True
            if r_put.status_code in (409, 422) and attempt < 2:
                time.sleep(0.6 * (attempt + 1))
                continue
            return False
        except Exception:
            if attempt < 2:
                time.sleep(0.6 * (attempt + 1))
                continue
            return False
    return False

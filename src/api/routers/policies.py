"""GET/POST /api/v1/policies — external YAML policy management with hot-reload support."""

from __future__ import annotations

import asyncio
import logging
import yaml
import os
from pathlib import Path
from typing import Any, Dict, List, Optional
from watchdog.events import FileSystemEventHandler
from watchdog.observers import Observer

from fastapi import APIRouter, HTTPException, BackgroundTasks

from ..models.policy import Policy

logger = logging.getLogger(__name__)
router = APIRouter()

# Configuration for external policy mounting
POLICIES_DIR = os.getenv("POLICIES_DIR", "/app/policies")
POLICY_RELOAD_INTERVAL = int(os.getenv("POLICY_RELOAD_INTERVAL", "60"))
ENABLE_HOT_RELOAD = os.getenv("ENABLE_HOT_RELOAD", "true").lower() == "true"

# Fallback to original location if external dir doesn't exist
if not Path(POLICIES_DIR).exists():
    POLICIES_DIR = os.path.join(
        os.path.dirname(__file__), "..", "..", "policy-engine", "policies"
    )

# Global policy cache
_policies_cache: Dict[str, List[dict]] = {"policies": [], "last_modified": 0}
_observer: Optional[Observer] = None


class PolicyReloadHandler(FileSystemEventHandler):
    """File system event handler for policy file changes."""
    
    def on_modified(self, event):
        """Handle file modification events."""
        if not event.is_directory and event.src_path.endswith('.yaml'):
            logger.info(f"Policy file modified: {event.src_path}")
            asyncio.create_task(_reload_policies_async())
    
    def on_created(self, event):
        """Handle file creation events."""
        if not event.is_directory and event.src_path.endswith('.yaml'):
            logger.info(f"Policy file created: {event.src_path}")
            asyncio.create_task(_reload_policies_async())
    
    def on_deleted(self, event):
        """Handle file deletion events."""
        if not event.is_directory and event.src_path.endswith('.yaml'):
            logger.info(f"Policy file deleted: {event.src_path}")
            asyncio.create_task(_reload_policies_async())


def _load_policies_from_dir(policies_dir: str) -> List[dict]:
    """Load all YAML policies from a directory."""
    policies = []
    policies_path = Path(policies_dir)
    
    if not policies_path.exists():
        logger.warning(f"Policies directory does not exist: {policies_dir}")
        return policies
    
    yaml_files = list(policies_path.glob("*.yaml"))
    logger.info(f"Loading {len(yaml_files)} policy files from {policies_dir}")
    
    for yaml_file in yaml_files:
        try:
            with open(yaml_file, 'r', encoding='utf-8') as f:
                data = yaml.safe_load(f)
            
            if data and "policies" in data:
                file_policies = data["policies"]
                if isinstance(file_policies, list):
                    policies.extend(file_policies)
                    logger.info(f"Loaded {len(file_policies)} policies from {yaml_file.name}")
                else:
                    logger.error(f"Invalid policy format in {yaml_file}: 'policies' must be a list")
            else:
                logger.warning(f"No 'policies' section found in {yaml_file}")
                
        except yaml.YAMLError as e:
            logger.error(f"Invalid YAML in {yaml_file}: {e}")
        except Exception as e:
            logger.error(f"Error loading {yaml_file}: {e}")
    
    return policies


def _load() -> List[dict]:
    """Load policies with caching support."""
    global _policies_cache
    
    policies_path = Path(POLICIES_DIR)
    current_modified = 0
    
    # Get latest modification time
    if policies_path.exists():
        current_modified = max(
            (f.stat().st_mtime for f in policies_path.glob("*.yaml")),
            default=0
        )
    
    # Return cached policies if not modified
    if current_modified <= _policies_cache["last_modified"]:
        return _policies_cache["policies"]
    
    # Reload policies
    policies = _load_policies_from_dir(POLICIES_DIR)
    _policies_cache = {
        "policies": policies,
        "last_modified": current_modified
    }
    
    logger.info(f"Loaded {len(policies)} policies from {POLICIES_DIR}")
    return policies


async def _reload_policies_async():
    """Async wrapper for policy reloading."""
    global _policies_cache
    policies_path = Path(POLICIES_DIR)
    
    if policies_path.exists():
        current_modified = max(
            (f.stat().st_mtime for f in policies_path.glob("*.yaml")),
            default=0
        )
        
        if current_modified > _policies_cache["last_modified"]:
            policies = _load_policies_from_dir(POLICIES_DIR)
            _policies_cache = {
                "policies": policies,
                "last_modified": current_modified
            }
            logger.info(f"Hot-reloaded {len(policies)} policies")


def _save(policies: list[dict]) -> None:
    """Save policies (disabled for external mounting - read-only)."""
    if Path(POLICIES_DIR).exists() and POLICIES_DIR != os.path.join(
        os.path.dirname(__file__), "..", "..", "policy-engine", "policies"
    ):
        raise HTTPException(
            status_code=403, 
            detail="Policy saving is disabled for external mounted directories"
        )
    
    # Fall back to original behavior for internal policies
    policy_file = os.path.join(POLICIES_DIR, "default.yaml")
    with open(policy_file, "w") as f:
        yaml.dump({"policies": policies}, f, default_flow_style=False)


def _start_file_watcher():
    """Start watching the policies directory for changes."""
    global _observer
    
    if not ENABLE_HOT_RELOAD or not Path(POLICIES_DIR).exists():
        return
    
    try:
        _observer = Observer()
        handler = PolicyReloadHandler()
        _observer.schedule(handler, POLICIES_DIR, recursive=False)
        _observer.start()
        logger.info(f"Started watching policy directory: {POLICIES_DIR}")
    except Exception as e:
        logger.error(f"Failed to start file watcher: {e}")


# Initialize file watcher on module import
_start_file_watcher()


@router.get("/policies")
async def list_policies() -> dict:
    """List all loaded policies with metadata."""
    policies = _load()
    return {
        "policies": policies,
        "policies_dir": POLICIES_DIR,
        "policies_count": len(policies),
        "hot_reload_enabled": ENABLE_HOT_RELOAD,
        "last_modified": _policies_cache["last_modified"]
    }


@router.get("/policies/{name}")
async def get_policy(name: str) -> dict:
    """Get a specific policy by name."""
    for p in _load():
        if p.get("name") == name:
            return p
    raise HTTPException(status_code=404, detail=f"Policy '{name}' not found")


@router.post("/policies", status_code=201)
async def create_policy(policy: Policy) -> dict:
    """Create a new policy (disabled for external mounting)."""
    if Path(POLICIES_DIR).exists() and POLICIES_DIR != os.path.join(
        os.path.dirname(__file__), "..", "..", "policy-engine", "policies"
    ):
        raise HTTPException(
            status_code=403,
            detail="Policy creation is disabled for external mounted directories. Please add policies directly to the mounted directory."
        )
    
    policies = _load()
    if any(p.get("name") == policy.name for p in policies):
        raise HTTPException(status_code=409, detail=f"Policy '{policy.name}' already exists")
    policies.append(policy.model_dump())
    _save(policies)
    return {"status": "created", "name": policy.name}


@router.delete("/policies/{name}", status_code=204)
async def delete_policy(name: str) -> None:
    """Delete a policy (disabled for external mounting)."""
    if Path(POLICIES_DIR).exists() and POLICIES_DIR != os.path.join(
        os.path.dirname(__file__), "..", "..", "policy-engine", "policies"
    ):
        raise HTTPException(
            status_code=403,
            detail="Policy deletion is disabled for external mounted directories. Please remove policies directly from the mounted directory."
        )
    
    policies = _load()
    new_policies = [p for p in policies if p.get("name") != name]
    if len(new_policies) == len(policies):
        raise HTTPException(status_code=404, detail=f"Policy '{name}' not found")
    _save(new_policies)


@router.post("/policies/reload")
async def reload_policies(background_tasks: BackgroundTasks) -> dict:
    """Force reload of policies from the external directory."""
    try:
        background_tasks.add_task(_reload_policies_async)
        return {
            "status": "reload_initiated",
            "policies_dir": POLICIES_DIR,
            "message": "Policy reload initiated in the background"
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to initiate policy reload: {e}")


@router.post("/policies/validate")
async def validate_policy_file(file_path: str) -> dict:
    """Validate a policy file without loading it."""
    try:
        path = Path(file_path)
        if not path.exists():
            raise HTTPException(status_code=404, detail=f"File not found: {file_path}")
        
        if not path.suffix.lower() == '.yaml':
            raise HTTPException(status_code=400, detail="File must be a YAML file")
        
        with open(path, 'r', encoding='utf-8') as f:
            data = yaml.safe_load(f)
        
        if not data:
            return {"valid": False, "error": "Empty file"}
        
        if "policies" not in data:
            return {"valid": False, "error": "Missing 'policies' section"}
        
        policies = data["policies"]
        if not isinstance(policies, list):
            return {"valid": False, "error": "'policies' must be a list"}
        
        # Validate each policy
        for i, policy in enumerate(policies):
            if not isinstance(policy, dict):
                return {"valid": False, "error": f"Policy {i} must be a dictionary"}
            
            if "name" not in policy:
                return {"valid": False, "error": f"Policy {i} missing 'name' field"}
            
            if "rules" not in policy:
                return {"valid": False, "error": f"Policy '{policy.get('name', i)}' missing 'rules' field"}
            
            rules = policy["rules"]
            if not isinstance(rules, list):
                return {"valid": False, "error": f"Policy '{policy.get('name')}' 'rules' must be a list"}
        
        return {
            "valid": True,
            "policies_count": len(policies),
            "policies": [p.get("name", f"policy_{i}") for i, p in enumerate(policies)]
        }
        
    except yaml.YAMLError as e:
        return {"valid": False, "error": f"Invalid YAML: {e}"}
    except Exception as e:
        return {"valid": False, "error": str(e)}


@router.get("/policies/status")
async def get_policy_status() -> dict:
    """Get policy loading status and directory information."""
    policies_path = Path(POLICIES_DIR)
    
    status = {
        "policies_dir": POLICIES_DIR,
        "hot_reload_enabled": ENABLE_HOT_RELOAD,
        "policies_loaded": len(_policies_cache["policies"]),
        "last_modified": _policies_cache["last_modified"],
        "directory_exists": policies_path.exists(),
        "is_external_mount": POLICIES_DIR != os.path.join(
            os.path.dirname(__file__), "..", "..", "policy-engine", "policies"
        ),
        "yaml_files": []
    }
    
    if policies_path.exists():
        yaml_files = list(policies_path.glob("*.yaml"))
        status["yaml_files"] = [
            {
                "name": f.name,
                "size": f.stat().st_size,
                "modified": f.stat().st_mtime
            }
            for f in yaml_files
        ]
    
    return status

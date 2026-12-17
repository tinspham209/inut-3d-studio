# INUT 3D Studio — Multi-Agent Doctor Report

- **Timestamp (UTC)**: `2026-12-17T07:24:16+00:00`
- **Overall Status**: `NEEDS_REVIEW`
- **Deterministic Blender Stack Ready**: `True`
- **Installed AI Coding Agents**: `['codex', 'claude', 'opencode', 'agy']`
- **Selected Agent**: `codex`
- **Selected Agent Live Vision Ready**: `False`

## Check Summary

| Check | Status | Key Observation |
| --- | --- | --- |
| `apple_silicon_host` | **PASS** | architecture=arm64; cpu_brand=Apple M5; memory_gb=16.0 |
| `blender_discovery` | **PASS** | version_line=Blender 5.2.6 LTS |
| `blender_background_and_api` | **PASS** | {"exit_code": 0, "capabilities": {"blender_version": "5.2.6 LTS", "blender_python": "3.13.13", "has_wm_stl_export": true |
| `blender_nonzero_exit_on_exception` | **PASS** | actual_exit_code=42 |
| `blender_stl_and_workbench_smoke` | **PASS** | stl_binary_span_mm=[20.0, 20.0, 20.0] |
| `ai_coding_agents_discovery` | **PASS** | installed_agents=['codex', 'claude', 'opencode', 'agy']; selected_agent=codex |
| `ai_agent_live_image_inspection` | **NEEDS_REVIEW** | selected_agent=codex; note=Agent 'codex' is installed, but not authenticated in this shell. Authenticate 'codex', switch agents via `--agent <codex|claude|opencode|agy>`, or use `--agent none` for interactive IDE sessions. |

## Detailed Findings

```json
[
  {
    "name": "apple_silicon_host",
    "status": "PASS",
    "details": {
      "os": "macOS-27.2.1-arm64-arm-64bit-Mach-O",
      "architecture": "arm64",
      "cpu_brand": "Apple M5",
      "memory_gb": 16.0,
      "host_python": "3.14.6"
    }
  },
  {
    "name": "blender_discovery",
    "status": "PASS",
    "details": {
      "executable": "/opt/homebrew/bin/blender",
      "version_line": "Blender 5.2.6 LTS",
      "exit_code": 0
    }
  },
  {
    "name": "blender_background_and_api",
    "status": "PASS",
    "details": {
      "exit_code": 0,
      "capabilities": {
        "blender_version": "5.2.6 LTS",
        "blender_python": "3.13.13",
        "has_wm_stl_export": true,
        "has_wm_stl_import": true,
        "has_import_curve_svg": true,
        "has_bmesh": true,
        "has_mathutils": true,
        "engines": {
          "BLENDER_WORKBENCH": true,
          "BLENDER_EEVEE": true,
          "CYCLES": true
        }
      },
      "stderr_tail": ""
    }
  },
  {
    "name": "blender_nonzero_exit_on_exception",
    "status": "PASS",
    "details": {
      "expected_exit_code": 42,
      "actual_exit_code": 42
    }
  },
  {
    "name": "blender_stl_and_workbench_smoke",
    "status": "PASS",
    "details": {
      "exit_code": 0,
      "stl_triangles": 12,
      "stl_binary_span_mm": [
        20.0,
        20.0,
        20.0
      ],
      "stl_reimported_dims_mm": [
        20.0,
        20.0,
        20.0
      ],
      "workbench_png_bytes": 47852
    }
  },
  {
    "name": "ai_coding_agents_discovery",
    "status": "PASS",
    "details": {
      "requested_agent": "auto",
      "selected_agent": "codex",
      "installed_agents": [
        "codex",
        "claude",
        "opencode",
        "agy"
      ],
      "interactive_handoff_supported": true,
      "custom_adapter_supported": true,
      "agents": [
        {
          "name": "codex",
          "installed": true,
          "executable": "/opt/homebrew/bin/codex",
          "native_image_flag": true,
          "version": "codex-cli 0.178.0"
        },
        {
          "name": "claude",
          "installed": true,
          "executable": "/opt/homebrew/bin/claude",
          "native_image_flag": false,
          "version": "2.1.345 (Claude Code)"
        },
        {
          "name": "opencode",
          "installed": true,
          "executable": "/opt/homebrew/bin/opencode",
          "native_image_flag": true,
          "version": "1.19.6"
        },
        {
          "name": "agy",
          "installed": true,
          "executable": "/Users/tin.phamv/.local/bin/agy",
          "native_image_flag": false,
          "version": "1.5.32"
        },
        {
          "name": "gemini",
          "installed": false,
          "executable": null,
          "native_image_flag": false,
          "version": null
        }
      ]
    }
  },
  {
    "name": "ai_agent_live_image_inspection",
    "status": "NEEDS_REVIEW",
    "details": {
      "selected_agent": "codex",
      "exit_code": 1,
      "note": "Agent 'codex' is installed, but not authenticated in this shell. Authenticate 'codex', switch agents via `--agent <codex|claude|opencode|agy>`, or use `--agent none` for interactive IDE sessions.",
      "stdout_excerpt": "",
      "stderr_excerpt": "warning: Untrusted project-local configuration is disabled. Run `codex exec --trust` to allow project configuration and MCP servers for this and future chats in the project, including MCP commands outside the sandbox. Explicitly untrusted projects must have their trust setting updated first.\nReading prompt from stdin...\nError: Not logged in. Run `codex login` or set CODEX_API_KEY."
    }
  }
]
```

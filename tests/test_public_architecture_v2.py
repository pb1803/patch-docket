from patch_docket.public_explorer import typed_architecture, component_for_path


def test_local_architecture_contract_uses_source_evidence():
    paths = ["apps/web/package.json", "apps/web/src/App.tsx", "apps/api/main.py"]
    result = typed_architecture(paths, [{"from": "apps/web/src/App.tsx",
                                        "to": "apps/api/main.py", "evidence_line": 8}])
    assert result["schema_version"] == "2.0"
    assert component_for_path("apps/web/src/App.tsx") == "apps/web"
    assert result["coverage"]["manifest_bodies_read"] == 0
    assert any(edge["kind"] == "static_import" and edge["evidence"][0]["line"] == 8
               for edge in result["edges"])

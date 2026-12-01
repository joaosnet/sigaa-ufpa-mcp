# Serviço Google Drive

> 15 nodes · cohesion 0.21

## Key Concepts

- **GoogleDriveService** (20 connections) — `sigaa_mcp/drive_service.py`
- **_maybe_upload_to_drive()** (6 connections) — `sigaa_mcp/flows/academico.py`
- **.upload_arquivo()** (4 connections) — `sigaa_mcp/drive_service.py`
- **.download_bytes()** (3 connections) — `sigaa_mcp/drive_service.py`
- **.download_com_data_uri()** (3 connections) — `sigaa_mcp/drive_service.py`
- **.download_em_base64()** (3 connections) — `sigaa_mcp/drive_service.py`
- **._initialize_service()** (3 connections) — `sigaa_mcp/drive_service.py`
- **.listar_arquivos_na_pasta()** (3 connections) — `sigaa_mcp/drive_service.py`
- **Any** (3 connections)
- **._get_oauth_credentials()** (2 connections) — `sigaa_mcp/drive_service.py`
- **.__init__()** (2 connections) — `sigaa_mcp/drive_service.py`
- **.obter_mime_type()** (2 connections) — `sigaa_mcp/drive_service.py`
- **.upload_bytes()** (2 connections) — `sigaa_mcp/drive_service.py`
- **Path** (1 connections)
- **Google Drive v3 client authenticated via OAuth 2.0 (100% optional).** (1 connections) — `sigaa_mcp/drive_service.py`

## Relationships

- [Parsers do AVA](Parsers_do_AVA.md) (6 shared connections)
- [Helpers de Configuração do Drive](Helpers_de_Configuração_do_Drive.md) (6 shared connections)
- [App Painel Acadêmico e Tools](App_Painel_Acadêmico_e_Tools.md) (2 shared connections)

## Source Files

- `sigaa_mcp/drive_service.py`
- `sigaa_mcp/flows/academico.py`

## Audit Trail

- EXTRACTED: 33 (92%)
- INFERRED: 3 (8%)
- AMBIGUOUS: 0 (0%)

---

*Part of the graphify knowledge wiki. See [index](index.md) to navigate.*
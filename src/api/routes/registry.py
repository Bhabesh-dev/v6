from flask import Blueprint, request
from src.api.envelope import success_response, error_response
from src.services.registry_service import RegistryService

registry_bp = Blueprint('registry', __name__)

@registry_bp.route('/api/v1/datasets', methods=['GET'])
def list_datasets():
    try: return success_response(RegistryService.get_all_datasets())
    except Exception as e: return error_response("REGISTRY_FETCH_FAILED", str(e), 500)

@registry_bp.route('/api/v1/datasets', methods=['POST'])
def create_dataset():
    try:
        RegistryService.provision_dataset(request.json.get('name'), request.json.get('partitions', []), request.json.get('primary_key', 'row_id'))
        return success_response({"message": "Dataset successfully provisioned."})
    except Exception as e: return error_response("PROVISIONING_FAILED", str(e), 500)
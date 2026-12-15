import logging
import json
import os
from typing import Any, Dict
import requests
import urllib3

from utils import Config

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
    
def getMasterBackendClient() -> "BackendClient":
    """Get a backend client instance using the master token"""
    token = os.getenv("ENGINE_MASTER_TOKEN", "").strip('"').strip("'")
    if not token:
        raise ValueError("ENGINE_MASTER_TOKEN environment variable is not set")
    return BackendClient(Config(), token)

class BackendClient:
    def __init__(self, config, token: str):
        self.base_url =  config.DIRECTUS_URL
        self.token = token
        disable_ssl_verify = os.getenv("ENGINE_DISABLE_SSL_VERIFY", "false") == "true"
        self.verify_ssl = not disable_ssl_verify
        self.headers = {
            "Authorization": f"Bearer {self.token}",
            "Content-Type": "application/json"
        }
        
        if disable_ssl_verify:
            logging.warning("SSL verification is disabled for Backend Client")
    
    def _make_request(self, method: str, endpoint: str, params: Dict[str, Any] = None, data: Dict[str, Any] = None) -> Dict[str, Any]:
        """Make a direct HTTP request to the Directus API"""
        url = f"{self.base_url}{endpoint}"
        response = None
        
        try:
            if method == "GET":
                response = requests.get(url, headers=self.headers, params=params, verify=self.verify_ssl)
            elif method == "POST":
                response = requests.post(url, headers=self.headers, json=data, verify=self.verify_ssl)
            elif method == "PATCH":
                response = requests.patch(url, headers=self.headers, json=data, verify=self.verify_ssl)
            elif method == "DELETE":
                response = requests.delete(url, headers=self.headers, verify=self.verify_ssl)
            else:
                raise ValueError(f"Unsupported HTTP method: {method}")
            
            if(response.status_code >= 400):           
                response.raise_for_status()                
            
            return response.json() if response.text else {}
        except requests.exceptions.RequestException as e:
            logging.error(f"Backend request failed: {e} -> {response.text if response is not None else "no response"}")
            raise Exception(f"Failed to request the backend!")

    def get_user_info(self) -> Dict[str, Any]:
        """Get user information based on the token"""
        meResponse = self._make_request("GET", "/users/me")
        
        response = self._make_request("GET", f"/users/{meResponse.get('data', {}).get('id')}")
        
        return response.get("data", {})
    
    def search(self, collection_name: str, query: Dict[str, Any], fields: list = None) -> list:
        """Search for items in a collection"""
        params = {
            "filter": json.dumps(query) if isinstance(query, dict) else query
        }
        
        if fields:
            # Convert list to comma-separated string for Directus API
            params["fields"] = ",".join(fields) if isinstance(fields, list) else fields
            
        response = self._make_request("GET", f"/items/{collection_name}", params=params)
        return response.get("data", [])

    def get_item(self, collection_name: str, item_id: str) -> Dict[str, Any]:
        """Get a single item from a collection by ID"""
        response = self._make_request("GET", f"/items/{collection_name}/{item_id}")
        return response.get("data", {})

    def get_collection(self, collection_name: str) -> list:
        """Get all items from a collection"""
        response = self._make_request("GET", f"/items/{collection_name}")
        return response.get("data", [])
    
    def create(self, collection_name: str, data: Dict[str, Any]) -> Dict[str, Any]:
        """Create a new item in a collection"""
        response = self._make_request("POST", f"/items/{collection_name}", data=data)
        return response.get("data", {})
    
    def update(self, collection_name: str, item_id: str, data: Dict[str, Any]) -> Dict[str, Any]:
        """Update an existing item in a collection"""
        response = self._make_request("PATCH", f"/items/{collection_name}/{item_id}", data=data)
        return response.get("data", {})
    
    def delete(self, collection_name: str, item_id: str) -> None:
        """Delete an item from a collection"""
        self._make_request("DELETE", f"/items/{collection_name}/{item_id}")
        
    def download_file(self, file_id: str, save_path: str) -> None:
        """Download a file from Directus and save it locally"""
        url = f"{self.base_url}/assets/{file_id}"
        try:
            response = requests.get(url, headers=self.headers, stream=True, verify=self.verify_ssl)
            response.raise_for_status()
            
            with open(save_path, 'wb') as f:
                for chunk in response.iter_content(chunk_size=8192):
                    f.write(chunk)
        except requests.exceptions.RequestException as e:
            logging.error(f"File download failed: {e} -> {response.text if response else 'No response'}")
            raise Exception(f"Failed to download file: {str(e)}")
    
    def upload_file(self, file_obj, filename: str = None) -> Dict[str, Any]:
        """Upload a file to Directus files library"""
        url = f"{self.base_url}/files"
        
        # Create headers without Content-Type for multipart/form-data
        headers = {
            "Authorization": f"Bearer {self.token}"
        }
        
        try:
            files = {'file': (filename or file_obj.name, file_obj, 'application/octet-stream')}
            response = requests.post(url, headers=headers, files=files, verify=self.verify_ssl)
            
            if response.status_code >= 400:
                logging.error(f"File upload failed: {response.status_code} \r\n\t - {response.text}")
                response.raise_for_status()
            
            data = response.json().get("data", {})
            return data
        except requests.exceptions.RequestException as e:
            logging.error(f"File upload failed: {e}")
            raise Exception(f"Failed to upload file: {str(e)}")
"""Validation and private disk storage for milestone deliverables."""
import json
import mimetypes
import uuid
from pathlib import Path
from urllib.parse import urlsplit
from flask import current_app, request
from werkzeug.exceptions import RequestEntityTooLarge
from werkzeug.utils import secure_filename

MAX_FILE_SIZE = 10 * 1024 * 1024
MAX_REQUEST_SIZE = 52 * 1024 * 1024
ALLOWED_EXTENSIONS = {'pdf', 'txt', 'md', 'csv', 'json', 'zip', 'doc', 'docx', 'xls', 'xlsx', 'ppt', 'pptx', 'png', 'jpg', 'jpeg', 'gif', 'webp', 'mp4'}

class SubmissionValidationError(ValueError):
    pass

class WorkSubmissionService:
    @staticmethod
    def request_payload():
        request.max_content_length = MAX_REQUEST_SIZE
        try:
            if request.mimetype == 'multipart/form-data':
                try:
                    links = json.loads(request.form.get('links', '[]'))
                except (ValueError, TypeError):
                    raise SubmissionValidationError('Links must be a JSON array.')
                return {'notes': request.form.get('notes', ''), 'links': links}, request.files.getlist('files')
            if request.is_json:
                data = request.get_json(silent=True)
                if not isinstance(data, dict):
                    raise SubmissionValidationError('Submission must be a JSON object.')
                return data, []
            raise SubmissionValidationError('Send notes, links or files with your submission.')
        except RequestEntityTooLarge:
            raise SubmissionValidationError('Submission request is too large (maximum 52 MB).')

    @staticmethod
    def validate(data, files):
        if not isinstance(data, dict):
            raise SubmissionValidationError('Submission details are required.')
        notes = data.get('notes', '')
        links = data.get('links', [])
        if not isinstance(notes, str) or len(notes) > 10000:
            raise SubmissionValidationError('Notes must be text, at most 10,000 characters.')
        notes = notes.strip()
        if not isinstance(links, list) or len(links) > 10:
            raise SubmissionValidationError('Provide at most 10 links.')
        cleaned_links = []
        for link in links:
            if not isinstance(link, str) or len(link) > 2048:
                raise SubmissionValidationError('Each link must be a URL of at most 2,048 characters.')
            link = link.strip()
            try:
                parts = urlsplit(link)
                valid = parts.scheme.lower() in ('http', 'https') and parts.hostname and not parts.username and not parts.password and not any(c.isspace() or ord(c) < 32 for c in link)
                parts.port
            except ValueError:
                valid = False
            if not valid:
                raise SubmissionValidationError('Links must be valid http:// or https:// URLs.')
            cleaned_links.append(link)
        if len(files) > 5:
            raise SubmissionValidationError('Attach at most 5 files.')
        prepared = []
        for file in files:
            name = secure_filename(file.filename or '')
            extension = name.rsplit('.', 1)[-1].lower() if '.' in name else ''
            if not name or len(name) > 255 or extension not in ALLOWED_EXTENSIONS:
                raise SubmissionValidationError('Unsupported file type. Use documents, images, text, video or a ZIP archive.')
            contents = file.stream.read(MAX_FILE_SIZE + 1)
            if len(contents) > MAX_FILE_SIZE:
                raise SubmissionValidationError('Each file must be no larger than 10 MB.')
            if not contents:
                raise SubmissionValidationError('Empty files cannot be submitted.')
            prepared.append({'name': name, 'contents': contents, 'storage_name': f'{uuid.uuid4().hex}.{extension}', 'content_type': mimetypes.guess_type(name)[0] or 'application/octet-stream'})
        if not notes and not cleaned_links and not prepared:
            raise SubmissionValidationError('Add notes, a link, or a file before submitting work.')
        return notes, cleaned_links, prepared

    @staticmethod
    def root():
        root = Path(current_app.config.get('PRIVATE_SUBMISSIONS_DIR') or Path(current_app.root_path).parent / 'private_submissions').resolve()
        public_root = (Path(current_app.root_path).parent / 'uploads').resolve()
        if root == public_root or public_root in root.parents:
            raise OSError('Private submission storage must be outside public uploads.')
        return root

    def save(self, prepared, saved_paths):
        root = self.root()
        root.mkdir(parents=True, exist_ok=True)
        for item in prepared:
            path = root / item['storage_name']
            with path.open('xb') as target:
                saved_paths.append(path)
                target.write(item['contents'])

    @staticmethod
    def cleanup(paths):
        for path in paths:
            path.unlink(missing_ok=True)

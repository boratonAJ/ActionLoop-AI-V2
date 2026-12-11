# API Documentation

ActionLoop AI provides a comprehensive REST API for analysis workflows.

## 🌐 Live Documentation

When the application is running, access interactive API docs:

- **Swagger UI:** http://localhost:8000/docs
- **ReDoc:** http://localhost:8000/redoc
- **OpenAPI JSON:** http://localhost:8000/openapi.json

## 📍 API Base URL

```
http://localhost:8000/api
```

## 🔑 Authentication

API uses JWT tokens. Include in Authorization header:

```bash
curl -H "Authorization: Bearer <token>" http://localhost:8000/api/analyses
```

## 📊 Core Endpoints

### Health Check
```
GET /api/health
```
Check if API is running.

**Example:**
```bash
curl http://localhost:8000/api/health
```

**Response:**
```json
{
  "status": "ok",
  "application": "ActionLoop AI",
  "database": "postgresql",
  "environment": "local",
  "version": "2.2.0"
}
```

---

## 🔗 Resources

- **Live Docs:** http://localhost:8000/docs
- **OpenAPI Spec:** http://localhost:8000/openapi.json
- **Source Code:** `apps/api/`

---

**For complete API documentation, start the app and visit:** http://localhost:8000/docs


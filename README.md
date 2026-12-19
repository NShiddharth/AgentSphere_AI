# AgentSphere AI

**Full-Stack Multi-Agent RAG Intelligence & Autonomous Workflow Platform**

AgentSphere AI is a full-stack application that allows users to upload PDF documents, retrieve relevant information, ask questions and receive AI-generated answers with source citations.

## Architecture

| Component | Responsibility | Technology |
|---|---|---|
| Frontend | User interface, authentication and chat | React, JavaScript, Vite |
| Main Backend | Authentication, user management, APIs and business logic | Java 21, Spring Boot |
| AI Microservice | PDF processing, embeddings, retrieval and RAG workflow | Python, Flask, LangChain, LangGraph |
| Relational Database | Users, conversations, messages and document metadata | MySQL |
| Vector Database | Document embeddings and similarity search | ChromaDB |
| LLM | Context-aware answer generation | Google Gemini |

Spring Boot is the primary backend. Flask operates as a dedicated AI microservice. Business logic and user management remain in Spring Boot.

## Multi-Agent RAG Workflow

The LangGraph workflow contains five nodes:

1. **Coordinator** - coordinates the request and workflow.
2. **Retrieval** - retrieves relevant document chunks.
3. **Answer Generation** - generates an answer using retrieved context.
4. **Verification** - checks source citations and answer grounding.
5. **Writer** - prepares the final response.

Citation and grounding checks are automated safeguards, not a guarantee that every generated statement is factually correct.

## Key Features

- User registration, login and JWT authentication.
- PDF document upload and processing.
- Document embeddings and persistent vector storage.
- Context-aware question answering using RAG.
- Multi-stage LangGraph workflow.
- Source citations with document and page references.
- Conversation and message persistence.
- Backend-to-AI-service integration.
- Internal service authentication.
- Document ownership and user-scoped operations.

## Project Structure

```text
AgentSphere-AI/
|-- frontend/
|-- backend/
|-- ai-service/
|-- database/
|-- docs/
|-- .env.example
|-- .gitignore
|-- README.md
```

## Technology Stack

- Frontend: React, JavaScript, HTML, CSS, Vite
- Backend: Java 21, Spring Boot, Maven, Spring Security
- AI Service: Python, Flask, LangChain, LangGraph
- Database: MySQL 8
- Vector Store: ChromaDB
- LLM: Google Gemini
- Authentication: JWT
- Testing: JUnit, Mockito, Python unittest

## Local Development

### Backend
```powershell
cd backend
.\mvnw.cmd spring-boot:run
```
Backend URL: http://localhost:8080

### AI Microservice
```powershell
cd ai-service
.\.venv\Scripts\Activate.ps1
python run.py
```
AI service URL: http://localhost:5000

### Frontend
```powershell
cd frontend
npm run dev
```
Frontend URL: http://localhost:5173

## Environment Configuration

Refer to .env.example for environment variable names. Configure actual credentials in the respective runtime environments. Never commit real credentials, API keys, JWT secrets or local .env files.

## Project Status

Core frontend, backend and AI-service functionality has been implemented. Automated tests and local integration checks have been performed during development.

This project is under active development.

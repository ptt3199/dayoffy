# Contributing to Dayoffy

We welcome contributions! Please follow these steps:

1. **Fork & Clone**: Fork the repository and clone it locally.
2. **Setup**: Use `uv` to install dependencies or use Docker Compose for a full
   environment.
3. **Branching**: Create a feature branch `feature/my-new-feature`.
4. **Coding Standards**:
   - Use Pydantic for models.
   - Use Boto3 resource API.
   - Run lints/formatting (black/isort) before committing.
5. **Testing**: Add tests for new features.
6. **PR**: Submit a Pull Request describing your changes.

## Development Tips

- **Socket Mode**: Ensure `SLACK_APP_TOKEN` is set for local dev to avoid ngrok.
- **DynamoDB Local**: Use `http://localhost:8001` (DynamoDB Admin) to visualize
  data.

FROM python:3.9-slim

WORKDIR /app

# This copies everything, INCLUDING the new .ttf font file
COPY . .

RUN pip install -r requirements.txt

EXPOSE 5000

CMD ["python", "app.py"]
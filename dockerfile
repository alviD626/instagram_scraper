FROM python:3.10.12
WORKDIR /app
COPY . /app
RUN pip install --upgrade pip --timeout 1000
RUN pip install -r requirements.txt
CMD ["python", "instaloader_login.py"]
# EXPOSE 6000
EXPOSE 80
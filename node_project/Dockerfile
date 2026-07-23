FROM node:14-slim

WORKDIR /app

COPY package.json .
RUN npm install

COPY io_service.js .

EXPOSE 5000

CMD ["node", "io_service.js"]
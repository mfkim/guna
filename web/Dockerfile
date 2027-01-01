FROM node:26-alpine

RUN npm install -g pnpm@10

WORKDIR /web

COPY package.json pnpm-lock.yaml* ./
RUN if [ -f pnpm-lock.yaml ]; then pnpm install --frozen-lockfile; else pnpm install; fi

EXPOSE 5173
CMD ["pnpm", "dev"]

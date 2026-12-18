FROM node:22-alpine AS builder
WORKDIR /app

COPY package.json package-lock.json* ./
RUN npm install

COPY . .
ARG NEXT_PUBLIC_API_BASE_URL=http://localhost:8000/api/v1
ARG NEXT_PUBLIC_EMERGENCY_HELPLINE=108
ARG NEXT_PUBLIC_EMERGENCY_SMS_NUMBER=+911080000108
ENV NEXT_PUBLIC_API_BASE_URL=$NEXT_PUBLIC_API_BASE_URL
ENV NEXT_PUBLIC_EMERGENCY_HELPLINE=$NEXT_PUBLIC_EMERGENCY_HELPLINE
ENV NEXT_PUBLIC_EMERGENCY_SMS_NUMBER=$NEXT_PUBLIC_EMERGENCY_SMS_NUMBER

RUN npm run build

FROM node:22-alpine AS runner
WORKDIR /app
ENV NODE_ENV=production

COPY --from=builder /app/public ./public
COPY --from=builder /app/.next/standalone ./
COPY --from=builder /app/.next/static ./.next/static

EXPOSE 3000
CMD ["node", "server.js"]

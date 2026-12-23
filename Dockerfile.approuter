# SAP Application Router — the authentication layer in front of the accelerator.
#
# Built as its own image rather than reusing agent-approuter:latest from the
# registry: that tag belongs to another team and a re-push would silently change
# this app's auth layer.
#
# The image carries no configuration. xs-app.json is mounted at /app/xs-app.json
# from a ConfigMap, and the XSUAA credentials from the binding secret under
# /bindings — both at runtime, so neither is ever baked in.
FROM node:22-alpine

WORKDIR /app

RUN npm init -y >/dev/null 2>&1 \
 && npm install --omit=dev @sap/approuter \
 && npm cache clean --force

ENV PORT=5000
EXPOSE 5000

# uid 1000, provided by the official node image.
USER node

CMD ["node", "node_modules/@sap/approuter/approuter.js"]

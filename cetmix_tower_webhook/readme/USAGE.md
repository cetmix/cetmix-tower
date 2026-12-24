When a request is received, Cetmix Tower will search for the webhook with the matching endpoint and authenticate the request using the selected authenticator. In case of successful authentication webhook code is run. Each webhook call is logged. Logs are available under the  "Cetmix Tower > Logs > Webhook Calls" menu or under the "Logs" button directly in the Webhook.

Values of sensitive headers and payload keys, such as `Authorization`, `Cookie` or `password`, and the secrets used in the webhook and authenticator code are shown as `*****` in the logs. If the code crashes, the caller gets only the generic `Webhook error` message. The error itself is available in the log.

Please refer to the [official documentation](https://tower.cetmix.com) for detailed usage instructions.

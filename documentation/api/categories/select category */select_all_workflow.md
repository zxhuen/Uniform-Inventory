
flowchart TD
    A["GET Categories"] --> B["SELECT all categories"]
    B --> C["Return category records"]
    C --> D["HTTP 200 Response"]

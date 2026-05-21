from typing_extensions import override
from comfy_api.latest import ComfyExtension

from . import nodes


class Extension(ComfyExtension):
    @override
    async def get_node_list(self):
        return [
            nodes.PersonaPalette,
            nodes.IrodoriTTSRefConnector,
            nodes.UnloadPersonaPalette,
        ]


async def comfy_entrypoint():
    return Extension()


NODE_CLASS_MAPPINGS = nodes.NODE_CLASS_MAPPINGS
NODE_DISPLAY_NAME_MAPPINGS = nodes.NODE_DISPLAY_NAME_MAPPINGS

__all__ = [
    "NODE_CLASS_MAPPINGS",
    "NODE_DISPLAY_NAME_MAPPINGS",
    "comfy_entrypoint",
]

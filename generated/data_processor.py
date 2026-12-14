from typing import List, Dict, Any


class DataProcessor:
    """Processes a list of dictionaries with filtering, grouping, and summarizing capabilities."""

    def __init__(self, data: List[Dict[str, Any]]) -> None:
        self.data = data

    def filter_by(self, key: str, value: Any) -> List[Dict[str, Any]]:
        """Return a list of dictionaries where the given key matches the specified value."""
        return [item for item in self.data if item.get(key) == value]

    def group_by(self, key: str) -> Dict[Any, List[Dict[str, Any]]]:
        """Return a dictionary grouping items by the specified key."""
        grouped = {}
        for item in self.data:
            group_key = item.get(key)
            if group_key not in grouped:
                grouped[group_key] = []
            grouped[group_key].append(item)
        return grouped

    def summarize(self) -> Dict[str, Any]:
        """Return a summary with count, keys present, and a sample row."""
        count = len(self.data)
        keys_present = set()
        for item in self.data:
            keys_present.update(item.keys())
        sample_row = self.data[0] if self.data else None
        return {
            "count": count,
            "keys_present": keys_present,
            "sample_row": sample_row
        }

from pydantic import BaseModel, ConfigDict, Field


class OverallAnalyticsResponse(BaseModel):
    total_routes: int = Field(ge=0)
    completed_routes: int = Field(ge=0)
    in_progress_routes: int = Field(ge=0)
    cancelled_routes: int = Field(ge=0)

    total_distance_km: float = Field(ge=0)
    average_route_distance_km: float = Field(ge=0)

    total_shipments: int = Field(ge=0)
    delivered_shipments: int = Field(ge=0)
    in_transit_shipments: int = Field(ge=0)
    pending_shipments: int = Field(ge=0)

    delivery_success_rate: float = Field(ge=0, le=100)
    average_delivery_time_minutes: float = Field(ge=0)


class DriverPerformanceResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    driver_id: int
    driver_name: str
    total_routes: int = Field(ge=0)
    completed_routes: int = Field(ge=0)
    total_distance_km: float = Field(ge=0)
    total_shipments: int = Field(ge=0)
    delivered_shipments: int = Field(ge=0)
    delivery_success_rate: float = Field(ge=0, le=100)

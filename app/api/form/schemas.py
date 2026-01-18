from typing import Literal, Optional, List
from pydantic import BaseModel, Field, constr


class TemplateInsert(BaseModel):
    name: str = Field(description="模板名称", min_length=1, max_length=128)
    description: str = Field(default=None, description='模板详情', max_length=512)
    remark: str = Field(default=None, description='备注', max_length=512)



class TemplatePublishSchema(BaseModel):
    tempcode: str = Field(description='模板唯一编码', pattern=r'^T[0-9]{12}')


class TemplateModify(BaseModel):
    tempcode: str = Field(description='模板唯一编码', pattern=r'^T[0-9]{12}')
    name: Optional[str] = Field(default=None, description="模板名称", min_length=1, max_length=128)
    description: Optional[str] = Field(default=None, description='模板详情', max_length=512)
    remark: Optional[str] = Field(default=None, description='备注', max_length=512)


class TemplateDeleteSchema(BaseModel):
    tempcode: List[constr(pattern=r'^T[0-9]{12}')] = Field(..., description='模板唯一编码')
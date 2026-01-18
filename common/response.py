from typing import Union, List, Dict, Tuple, Optional
from starlette import status
from pydantic.types import JsonValue
from fastapi.responses import JSONResponse, UJSONResponse


class ErrCode(object):
    """错误码"""
    # 公共错误
    SYSTEM_ERROR = (1000, '系统错误')
    QUERY_NOT_EXISTS = (1001, "数据不存在")
    QUERY_HAS_EXISTS = (1002, "数据已存在")
    COMMON_INTERNAL_ERR = (1004, '服务器错误')
    COMMON_PERMISSION_ERR = (1005, '无访问权限')
    REQUEST_PARAMS_ERROR = (1006, "请求参数错误")
    DB_INTEGRITY_ERROR = (1007, '数据冲突')
    DB_CONNECTION_ERROR = (1008, 'DB连接失败')
    TOO_MANY_REQUEST = (1009, "太多的请求")

    # 登录用户相关
    USER_NOT_EXISTS = (2000, '用户不存在')
    USER_HAS_EXISTS = (2001, '用户已存在')
    USER_NOT_ACTIVE = (2002, '用户未激活')
    UNAME_OR_PWD_ERROR = (2003, "用户名或密码错误")
    TOKEN_INVALID_ERROR = (2004, 'Token错误')
    TOKEN_EXPIRED_ERROR = (2005, 'Token过期')
    CAPTCHA_EXPIRED_ERROR = (2006, '验证码已过期')
    UNAME_HAS_OCCUPIED = (2007, "该用户名已被使用")

    # 文件相关
    FILE_TYPE_ERROR = (3000, "文件类型错误")
    FILE_MD5_ERROR = (3001, "文件校验失败")

    # 模板相关
    TEMPLATE_NOT_FOUND = (4001, '模板不存在')
    TEMPLATE_IS_ALREADY = (4002, '模板已存在')
    TEMPLATE_UNPUBLISHED = (4003, '模板未发布')
    TEMPLATE_PUBLISHED = (4004, '模板已发布')
    TEMPLATE_NOT_ACTIVE = (4005, '模板未激活')
    TEMPLATE_NOT_CONTENT = (4006, '模板未构建')
    TEMPLATE_FILL_NOT_FOUND = (4007, '模板填报记录不存在')
    TEMPLATE_FILL_IS_EXIST = (4008, '请勿重复填报表单')

    SHARE_HAS_EXPIRED = (5001, '分享链接已过期')



def response_ok(
    data: Optional[JsonValue] = None,
    msg: str = 'success',
    status_code = status.HTTP_200_OK,
    **kwargs
) -> JSONResponse:
    """正确返回"""
    ret = {'errcode': 0, 'errmsg': msg}
    if data is not None:
        ret['data'] = data
    ret.update({k:v for k, v in kwargs.items() if k not in ret})
    return JSONResponse(ret, status_code=status_code)


def response_err(
    errcode: Tuple[int, str],
    errmsg: Optional[str] = None,
    detail: Union[List, Dict, None]=None,
    status_code=status.HTTP_200_OK
) -> JSONResponse:
    """错误返回"""
    ret = {"errcode": errcode[0], "errmsg": errcode[1]}
    if errmsg is not None:
        ret['errmsg'] = errmsg
    if detail is not None:
        ret['detail'] = detail
    return JSONResponse(ret, status_code=status_code)

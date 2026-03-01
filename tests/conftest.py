import inspect
import asyncio


def pytest_pyfunc_call(pyfuncitem):
    """
    Minimal runner for coroutine test functions when pytest-asyncio is not installed.

    This hook will detect test functions declared with `async def` and run them
    in a fresh event loop, so the test suite can run without an external plugin.
    """
    testfunction = pyfuncitem.obj
    if inspect.iscoroutinefunction(testfunction):
        loop = asyncio.new_event_loop()
        try:
            # Only pass the arguments that the test function actually accepts
            sig = inspect.signature(testfunction)
            allowed = {k: v for k, v in pyfuncitem.funcargs.items() if k in sig.parameters}
            loop.run_until_complete(testfunction(**allowed))
        finally:
            loop.close()
        return True
    # For non-async tests, let pytest handle them as usual
    return None

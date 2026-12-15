"""The error raised by the core for invalid input."""


class InputError(ValueError):
    """Invalid input: a notebook that cannot be read, or inconsistent options.

    The message is meant for the user: the command line reports it as is and
    exits with status 2.
    """

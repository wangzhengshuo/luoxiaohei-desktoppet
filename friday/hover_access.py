"""A stationary pointer expresses intent; passing clicks and other-app drags do not."""
import math


class HoverAccess:
    def __init__(self,dwell=.7):
        self.dwell=dwell;self.since=None;self.pointer=None;self.pet_anchor=None
        self.ready=False;self.outside_since=None
        self.needs_exit=False
        self.observed_pointer=None;self.pointer_moved_at=-100.

    @property
    def pending(self):return self.since is not None and not self.ready

    def reset(self):
        self.since=None;self.pointer=None;self.pet_anchor=None
        self.ready=False;self.outside_since=None

    def update(self,now,pointer,pet_point,inside,*,buttons=False,typing=False,captured=False,disabled=False,airborne=False,moving=False):
        if self.observed_pointer is None or math.dist(pointer,self.observed_pointer)>2:
            self.pointer_moved_at=now
        self.observed_pointer=pointer
        if captured:
            self.ready=True;self.outside_since=None
            return True
        if self.needs_exit:
            if not inside:self.needs_exit=False
            self.reset();return False
        if disabled or typing or airborne:
            self.reset();return False
        if self.ready:
            if buttons and not inside:self.reset();return False
            if inside:self.outside_since=None
            elif self.outside_since is None:self.outside_since=now
            elif now-self.outside_since>.18:self.reset()
            return self.ready
        if buttons:self.reset();return False
        if not inside:
            self.reset();return False
        # Walking beneath a parked cursor is not an invitation to capture it.
        # A user moving onto the pet still latches the normal dwell interaction.
        if moving and self.since is None and now-self.pointer_moved_at>.3:
            self.reset();return False
        moved=self.pointer is not None and math.dist(pointer,self.pointer)>5
        pet_moved=self.pet_anchor is not None and math.dist(pet_point,self.pet_anchor)>10
        if self.since is None or moved or pet_moved:
            self.since=now;self.pointer=pointer;self.pet_anchor=pet_point
        if now-self.since>=self.dwell:self.ready=True
        return self.ready

    def should_pause(self,now):
        return self.ready or self.since is not None and now-self.since>=.1

    def release(self):
        self.reset();self.needs_exit=True
